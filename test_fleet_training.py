"""A future credential is an option for review, never a present qualification."""

from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from fleet_cases import DUE, shared, technician
from fleet_training import (
    qualifications,
    seats,
    package,
    shortlist,
    training,
    highlights,
    rank_package,
)
from model import Booking, Edge, Holding, Plan, Rule
from training_risk import slip_costs
from verify import verify


def context(c, p):
    return SimpleNamespace(
        case=c,
        plan=p,
        bookings={b.key: b for b in p.work},
        children={},
        commitments=set(),
        conditional=set(),
    )


def two_jobs(*, single=False, later=False, duration=60, other=False):
    names = ("A",) if single else ("A", "B")
    original = shared({a: Rule(((0, 1),), "release") for a in names}, turns=2)
    rare = Holding("special", DUE - 1, DUE + 480)
    incumbent = technician("I", team="work")
    people = {
        "I": replace(incumbent, holdings=incumbent.holdings + (rare,)),
        "C": technician("C", team="work"),
        "Other": technician("Other", cert="unrelated", team="work"),
    }
    if other:
        people["R"] = replace(people["I"], bemsid="SIM-R")
    slots = tuple(
        replace(s, roster=people, tools={"fixture": 2}) for s in original.slots
    )
    jobs = {k: replace(j, team="work") for k, j in original.jobs.items()}
    jobs["A"] = replace(
        jobs["A"],
        minutes=duration,
        requirements=(("fit",), ("special", "other pathway")),
    )
    c = replace(original, slots=slots, jobs=jobs)
    work = [Booking("A", slots[0].start, ("I",))]
    if not single:
        work.append(Booking("B", slots[int(later)].start, ("C",)))
    end = {b.key: b.start + c.jobs[b.key].minutes for b in work}
    p = Plan(work, {}, end, {k: v - DUE for k, v in end.items()})
    verify(c, p)
    return c, p


def projection(c, p, *, choices=None):
    ctx = context(c, p)
    groups, support = seats(
        ctx, c.slots, c.locks, choices or {}, {k: 100 for k in c.jobs}, 1
    )
    return next(
        package(ctx, k, items) for k, items in groups.items() if len(k[-1]) == 2
    )


def earn(c):
    def grant(s):
        trainee = s.roster["C"]
        cert = Holding("special", DUE, DUE + 480)
        return replace(
            s,
            roster=s.roster
            | {"C": replace(trainee, holdings=trainee.holdings + (cert,))},
        )

    return replace(c, slots=tuple(grant(s) for s in c.slots))


def switch(p):
    return replace(
        p, work=[replace(b, crew=(("I" if b.crew[0] == "C" else "C"),)) for b in p.work]
    )


class Coverage(TestCase):
    def test_one_acquisition_covers_every_requirement_or_there_is_no_recommendation(
        self,
    ):
        c, _ = two_jobs()
        j = c.jobs["A"]
        s = c.slots[0]
        valid, possible = qualifications(s, j, "work")
        self.assertEqual(valid, ("I",))
        self.assertEqual(possible, (("C", ("other pathway", "special")),))
        self.assertEqual(
            qualifications(s, replace(j, requirements=None), "work"), ((), ())
        )
        self.assertFalse(qualifications(s, replace(j, team="qa"), "work")[1])
        self.assertFalse(qualifications(s, j, "specialist")[1])
        person = s.roster["C"]
        inactive = Holding("special", DUE, DUE + 480, False)
        s = replace(
            s, roster={"C": replace(person, holdings=person.holdings + (inactive,))}
        )
        self.assertEqual(qualifications(s, j, "work")[1], (("C", ("other pathway",)),))
        self.assertFalse(
            qualifications(
                replace(s, roster={"C": replace(person, valid_until=s.start + 59)}),
                j,
                "work",
            )[1]
        )
        shared_cert = replace(j, requirements=(("x", "common"), ("y", "common")))
        self.assertEqual(
            qualifications(s, shared_cert, "work")[1], (("C", ("common",)),)
        )

    def test_one_for_one_swap_and_direct_substitution_match_independent_verifier(self):
        for single, mode in ((False, "exchange"), (True, "direct")):
            c, p = two_jobs(single=single)
            baseline = deepcopy((c, p))
            row = projection(c, p)
            self.assertEqual(row["band"], "single")
            self.assertEqual(row["candidates"], 1)
            self.assertEqual(row["slack_unknown"], 1)
            [item] = row["people"]
            self.assertEqual(item["method"], mode)
            self.assertEqual(
                item["coverage"],
                [dict(job="A", position=0, exchange=None if single else "B")],
            )
            self.assertEqual(item["slack_unknown"], 1)
            self.assertEqual(item["learn"], ["other pathway", "special"])
            self.assertEqual(item["bemsid"], "SIM-C")
            self.assertEqual(item["exchange"], None if single else "B")
            self.assertEqual(item["priority"], 1)
            self.assertEqual(item["additional"], 1)
            self.assertEqual(baseline, (c, p))
            with self.assertRaisesRegex(ValueError, "certification"):
                verify(c, switch(p))
            verify(earn(c), switch(p))
            self.assertEqual(p.total, switch(p).total)

    def test_other_duty_must_still_have_qualified_replacement(self):
        c, p = two_jobs()
        c = replace(
            c,
            jobs=c.jobs | {"B": replace(c.jobs["B"], requirements=(("extra",),))},
            slots=tuple(
                replace(
                    s,
                    roster=s.roster
                    | {
                        "C": replace(
                            s.roster["C"],
                            holdings=s.roster["C"].holdings
                            + (Holding("extra", DUE, DUE + 300),),
                        )
                    },
                )
                for s in c.slots
            ),
        )
        verify(c, p)
        row = projection(c, p)
        self.assertEqual(
            (row["candidates"], row["flexible"], row["shortlist"]), (1, 0, 0)
        )
        with self.assertRaisesRegex(ValueError, "certification"):
            verify(earn(c), switch(p))

    def test_current_backup_protected_both_directions_and_mentor_duty(self):
        c, p = two_jobs(other=True)
        self.assertEqual(projection(c, p)["band"], "flex")
        direct = projection(replace(c, locks=(p.work[0],)), p)
        self.assertEqual((direct["fixed"], direct["candidates"]), (1, 0))
        self.assertEqual(projection(replace(c, locks=(p.work[1],)), p)["flexible"], 0)
        c = replace(
            c,
            jobs=c.jobs | {"B": replace(c.jobs["B"], roles=("work", "mentor"))},
            slots=tuple(
                replace(
                    s,
                    roster=s.roster
                    | {
                        "Mentor": technician("Mentor", "mentor", team="work"),
                        "Backup": technician("Backup", "mentor", team="work"),
                    },
                )
                for s in c.slots
            ),
        )
        p = replace(p, work=[p.work[0], replace(p.work[1], crew=("C", "Mentor"))])
        verify(c, p)
        self.assertEqual(projection(c, p)["flexible"], 0)

    def test_known_slack_uses_recorded_threshold_not_remaining_shift(self):
        c, p = two_jobs()
        for minutes, critical in ((12, True), (13, False), (None, None)):
            r = projection(
                c, p, choices={"A": dict(slack_minutes=minutes, training_minutes=13)}
            )
            self.assertIs(r["people"][0]["example"]["critical"], critical)
        self.assertEqual(projection(c, p)["critical"], 0)

    def test_external_bookings_time_budget_and_transfers_remove_the_option(self):
        c, p = two_jobs(single=True)
        first = replace(c.slots[0], external=(("C", "outside"),))
        blocked = replace(c, slots=(first, c.slots[1]))
        verify(blocked, p)
        self.assertEqual(projection(blocked, p)["band"], "capacity")
        with self.assertRaisesRegex(ValueError, "overlap"):
            verify(earn(blocked), switch(p))
        for free in (False, True):
            c, p = two_jobs(later=True, duration=60 if free else 75)
            self.assertEqual(projection(c, p)["flexible"], int(free))
            new = replace(p, work=[replace(p.work[0], crew=("C",)), p.work[1]])
            if free:
                verify(earn(c), new)
                insufficient = replace(
                    c,
                    slots=tuple(
                        replace(
                            s,
                            roster=s.roster | {"C": replace(s.roster["C"], budget=134)},
                        )
                        for s in c.slots
                    ),
                )
                self.assertEqual(projection(insufficient, p)["flexible"], 0)
                with self.assertRaisesRegex(ValueError, "budget"):
                    verify(earn(insufficient), new)
            else:
                with self.assertRaisesRegex(ValueError, "transfer"):
                    verify(earn(c), new)

    def test_cannot_activate_a_new_person_if_the_incumbent_stays_active(self):
        c, p = two_jobs(later=True)
        first = replace(c.slots[0], external=(("Other", "outside"),))
        c = replace(c, slots=(first, c.slots[1]))
        p = replace(p, work=[p.work[0], replace(p.work[1], crew=("I",))])
        verify(c, p)
        self.assertEqual(projection(c, p)["flexible"], 0)
        shadow = replace(p, work=[replace(p.work[0], crew=("C",)), p.work[1]])
        with self.assertRaisesRegex(ValueError, "activation"):
            verify(earn(c), shadow)

    def test_filter_stability_unknown_exposure_and_read_only_mcp_projection(self):
        c, p = two_jobs()
        ctx = context(c, p)
        group, _ = seats(ctx, c.slots, (), {}, None, 1)
        items = sorted(
            (package(ctx, key, rows) for key, rows in group.items()), key=rank_package
        )
        self.assertIsNone(items[0]["target_cost"])
        self.assertIsNone(items[0]["people"][0]["slip_cost"])
        base = deepcopy(items)
        replay = SimpleNamespace(identity=lambda scene: dict(scene=scene))
        with patch(
            "fleet_training.analyze",
            return_value=(items, {}, dict(complete_cost=False)),
        ):
            v = training(replay, "busy", window="shift")
            self.assertEqual(v["summary"]["seats"], 2)
            v["packages"][0]["people"].clear()
            one = highlights(replay, "busy", window="shift", bemsid="SIM-C")
            self.assertEqual(len(one["packages"]), 1)
            self.assertEqual(one["packages"][0]["paths"][0]["bemsid"], "SIM-C")
            self.assertEqual(items, base)
            qa = training(replay, "busy", level="team", unit="qa")
            self.assertEqual(qa["summary"]["seats"], 0)
            self.assertEqual(qa["packages"], [])
            for filters in (
                dict(level="bad"),
                dict(unit="qa"),
                dict(window="year"),
                dict(level="superintendent", unit="bad"),
            ):
                with self.assertRaises(ValueError):
                    training(replay, "busy", **filters)

    def test_shortlist_emphasizes_complementary_seats(self):
        def option(keys):
            return dict(priority=None, additional=0, trial_seats=[(k, 0) for k in keys])

        people = [option("AB"), option("AB"), option("BC"), option("D")]
        count = shortlist(people, [SimpleNamespace(key=k, position=0) for k in "ABCD"])
        self.assertEqual(count, 3)
        self.assertEqual([p["additional"] for p in people], [2, 1, 1, 0])
        self.assertEqual([p["priority"] for p in people], [1, 2, 3, None])


class Sensitivity(TestCase):
    def test_tier_cross_fleet_and_shared_crew_do_not_double_count_paths(self):
        c, p = two_jobs(later=True)
        c = replace(
            c,
            jobs=c.jobs | {"B": replace(c.jobs["B"], parents=(Edge("A", lag=15),))},
            rules=c.rules | {"B": Rule(((0, 1), (180, 5)), "handoff", 15)},
        )
        p = replace(
            p,
            work=[p.work[0], replace(p.work[1], crew=("I",))],
            finish=p.finish | {"B": DUE + 165},
            penalties=p.penalties | {"B": 165},
        )
        verify(c, p)

        def increase(a, d):
            return d if a == "A" else min(15, d) + 5 * max(0, d - 15)

        effects = slip_costs(context(c, p), {"A": 0, "B": 15}, increase)
        self.assertEqual(effects, {"A": 480 + 15 + 465 * 5, "B": 15 + 465 * 5})
        p.penalties["B"] = None
        self.assertIsNone(slip_costs(context(c, p), {}, lambda *_: self.fail()))

    def test_gaps_absorb_delay_and_equal_starts_propagate_both_ways(self):
        c, p = two_jobs(later=True)
        c = replace(c, jobs=c.jobs | {"B": replace(c.jobs["B"], parents=(Edge("A"),))})
        self.assertEqual(
            slip_costs(context(c, p), {"A": 0, "B": 0}, lambda a, d: d),
            {"A": 480 + 465, "B": 480},
        )
        c, p = two_jobs()
        for kind, backward in (("SAME", 480), ("OVERLAP", 421)):
            c = replace(
                c, jobs=c.jobs | {"B": replace(c.jobs["B"], parents=(Edge("A", kind),))}
            )
            verify(c, p)
            self.assertEqual(
                slip_costs(context(c, p), {"A": 0, "B": 0}, lambda a, d: d),
                {"A": 960, "B": 480 + backward},
            )
