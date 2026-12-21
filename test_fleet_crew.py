"""Certificates, hard eligibility, mentoring and economic ties."""

from dataclasses import replace
import unittest

from experience import Clock, History
from fleet_cases import DUE, row, technician, unit
from fleet_crew import Approval, CrewPolicy, Evidence, metrics, prefer
from fleet_slack import margins, verify_margin
from fleet_oracle import candidate
from model import Booking, Case, Edge, Rule, Slot
from verify import verify


def example(*, mentor=False):
    people = {n: technician(n) for n in ("Mid", "High", "Low", "Other")}
    if mentor:
        people.update({n: technician(n, "mentor") for n in ("Coach", "Backup")})
    slots = tuple(
        Slot(
            DUE + 15 + 75 * i,
            DUE + 90 + 75 * i,
            0,
            frozenset("AB"),
            people,
            {"fixture": 2},
        )
        for i in range(4)
    )
    jobs = {
        "A-prep": unit("A", roles=("mentor", "work") if mentor else ("work",)),
        "A-close": unit("A", parents=(Edge("A-prep"),), earliest=slots[3].start),
        "B": unit("B"),
    }
    c = Case(
        (row("A", ["A-prep", "A-close"]), row("B", ["B"])),
        jobs,
        slots,
        DUE,
        "UTC",
        {"A": Rule(((0, 5),), "handoff", 300), "B": Rule(((0, 3),), "release")},
    )
    work = [
        Booking("A-prep", slots[0].start, ("Coach", "Mid") if mentor else ("Mid",)),
        Booking("B", slots[0].start, ("Other",)),
        Booking("A-close", slots[3].start, ("Mid",)),
    ]
    p = candidate(c, work, {})
    verify(c, p)
    return c, p


def assessments(c):
    return [
        Approval("SIM-" + n, k, "work", score, DUE - 100, DUE + 600, DUE - 5)
        for k in c.jobs
        for n, score in zip(("Mid", "High", "Low", "Other"), (2, 4, 1, 2))
    ]


def by_key(p):
    return {b.key: b.crew for b in p.work}


class MarginTests(unittest.TestCase):
    def test_witness_threshold_and_finish_limit(self):
        c, p = example()
        x = margins(c, p)
        self.assertEqual(x["A-prep"].minutes, 150)
        self.assertTrue(verify_margin(c, p, "A-prep", x["A-prep"]))
        self.assertEqual(x["A-close"].minutes, 0)
        self.assertEqual(x["B"].minutes, 0)
        for threshold, worker in [(149, "Low"), (150, "Low"), (151, "High")]:
            d = prefer(c, p, Evidence(DUE, assessments(c)), CrewPolicy(threshold))
            self.assertTrue(verify(c, d))
            self.assertEqual(d.total, p.total)
            self.assertEqual(d.finish, p.finish)
            self.assertEqual(d.penalties, p.penalties)
            self.assertEqual(
                [(b.key, b.start) for b in p.work], [(b.key, b.start) for b in d.work]
            )
            if threshold <= 150:
                self.assertEqual(by_key(d)["B"], ("High",))
                self.assertEqual(by_key(d)["A-prep"], (worker,))
                score = metrics(d)
                self.assertEqual(score["development"]["satisfied"], 1)
                self.assertEqual(score["critical"]["satisfied"], 2)
                self.assertTrue(verify_margin(c, d, "A-prep", margins(c, d)["A-prep"]))
            else:
                self.assertEqual(metrics(d)["development"]["opportunities"], 0)
                self.assertIn((worker,), [by_key(d)["B"], by_key(d)["A-prep"]])

    def test_tool_crew_and_cross_aircraft_successor(self):
        c, p = example()
        slots = list(c.slots)
        slots[2] = replace(slots[2], tools={"fixture": 0})
        narrow = replace(c, slots=tuple(slots))
        self.assertEqual(margins(narrow, p)["A-prep"].minutes, 75)
        slots[1] = replace(
            slots[1], external=(("Mid", "A"), ("High", "B"), ("Low", "A"))
        )
        with self.assertRaisesRegex(ValueError, "activation"):
            verify(replace(c, slots=tuple(slots)), p)
        # Reuse an already activated worker. Four different people would
        # exceed the hard three-person activation ceiling in this fixture.
        slots[1] = replace(
            slots[1], external=(("Mid", "A"), ("Other", "B"), ("Low", "A"))
        )
        full = replace(c, slots=tuple(slots))
        verify(full, p)
        self.assertEqual(margins(full, p)["A-prep"].minutes, 0)
        # Another aircraft's SAME edge invalidates otherwise idle capacity.
        cross = replace(
            c,
            jobs={
                **c.jobs,
                "B": replace(c.jobs["B"], parents=(Edge("A-prep", "SAME"),)),
            },
        )
        self.assertTrue(verify(cross, p))
        self.assertEqual(margins(cross, p)["A-prep"].minutes, 0)

    def test_unknown_is_not_training(self):
        c, p = example()
        for case in [
            replace(c, rules={"B": c.rules["B"]}),
            replace(
                c,
                rules={"A": c.rules["A"]},
                jobs={
                    **c.jobs,
                    "B": replace(c.jobs["B"], parents=(Edge("A-prep", "SS"),)),
                },
            ),
        ]:
            plan = candidate(case, p.work, {})
            d = prefer(case, plan, Evidence(DUE, assessments(case)), CrewPolicy(150))
            self.assertTrue(verify(case, d))
            self.assertIsNone(d.crew_choices["A-prep"]["slack_minutes"])
            self.assertEqual(by_key(d)["A-prep"], ("Mid",))
            self.assertIn("unknown slack", metrics(d)["skipped"])
            self.assertIsNone(d.total)

    def test_different_rotation_can_witness_slack_but_cannot_take_today(self):
        c, p = example()
        future = {n: technician(n) for n in ("Future", "OtherFuture")}
        slots = list(c.slots)
        slots[2] = replace(slots[2], shift=1, roster=future)
        slots[3] = replace(slots[3], shift=2)
        case = replace(c, slots=tuple(slots))
        m = margins(case, p)["A-prep"]
        self.assertTrue(verify_margin(case, p, "A-prep", m))
        self.assertEqual(m.witness.crew, ("Future",))
        evidence = Evidence(
            DUE,
            assessments(case)
            + [Approval("SIM-Future", "B", "work", 100, DUE - 100, DUE + 600, DUE)],
        )
        proposal = prefer(case, p, evidence, CrewPolicy(150))
        self.assertEqual(by_key(proposal)["B"], ("High",))
        self.assertEqual(proposal.work[-1], p.work[-1])


class EvidenceTests(unittest.TestCase):
    def test_approval_cutoff_expiry_revocation_and_task(self):
        c, p = example()
        base = assessments(c)
        high = next(a for a in base if a.task == "B" and a.bemsid == "SIM-High")
        person = c.slots[0].roster["High"]
        for record, expected in [
            (replace(high, approved=False, recorded=DUE), None),
            (replace(high, recorded=DUE + 1, level=10), 4),
            (replace(high, expires=DUE + 74, recorded=DUE), None),
            (replace(high, effective=DUE + 1, level=9), 4),
            (replace(high, role="mentor", level=77), 4),
        ]:
            e = Evidence(DUE, base + [record])
            self.assertEqual(e.score(person, "B", "work", DUE + 75), expected)
            self.assertIsNone(e.score(person, "missing", "work", DUE + 75))
        with self.assertRaises(ValueError):
            Evidence(DUE, base + [replace(high, level=9)])
        with self.assertRaises(ValueError):
            prefer(c, p, Evidence(DUE - 1, base), CrewPolicy(90))
        with self.assertRaises(ValueError):
            prefer(
                c,
                p,
                History(
                    DUE, [Clock("t", "SIM-High", "B", 1, 2, 3)], ["SIM-High"], ["B"]
                ),
                CrewPolicy(90),
            )
        d = prefer(c, p, Evidence(DUE, []), CrewPolicy(90))
        self.assertEqual(d.work, p.work)
        self.assertEqual(metrics(d)["skipped"]["missing approved assessment"], 3)

    def test_preserve_mentor_and_protected_seats(self):
        c, p = example(mentor=True)
        c = replace(c, locks=(p.work[1],))
        d = prefer(c, p, Evidence(DUE, assessments(c)), CrewPolicy(90))
        self.assertEqual(by_key(d)["A-prep"], ("Coach", "Low"))
        self.assertEqual(by_key(d)["B"], ("Other",))
        self.assertEqual(
            metrics(d)["skipped"], {"required lead or mentor": 1, "protected": 1}
        )
        self.assertTrue(verify(c, d))
        no_lead = replace(
            d,
            work=[
                replace(b, crew=("High", "Low")) if b.key == "A-prep" else b
                for b in d.work
            ],
        )
        with self.assertRaisesRegex(ValueError, "qualification"):
            verify(c, no_lead)
        with self.assertRaises(ValueError):
            CrewPolicy(90, frozenset({"mentor"}))
        with self.assertRaises(ValueError):
            CrewPolicy(0)

    def test_ineligible_or_unavailable_evidence(self):
        c, p = example()
        for patch in (
            dict(team="different"),
            dict(holdings=()),
            dict(valid_until=DUE + 74),
            dict(budget=50),
        ):
            roster = {
                **c.slots[0].roster,
                "High": replace(c.slots[0].roster["High"], **patch),
            }
            case = replace(c, slots=tuple(replace(s, roster=roster) for s in c.slots))
            d = prefer(case, p, Evidence(DUE, assessments(case)), CrewPolicy(150))
            self.assertNotIn("High", by_key(d)["B"])
            self.assertTrue(verify(case, d))
            if "budget" in patch:
                self.assertIn(
                    "preferred crew unavailable, fixed or duty limited",
                    metrics(d)["unmet"],
                )
        disabled = prefer(
            c, p, Evidence(DUE, assessments(c)), CrewPolicy(90, enabled=False)
        )
        self.assertEqual(disabled.work, p.work)
        self.assertEqual(metrics(disabled)["skipped"], {"disabled": 3})
