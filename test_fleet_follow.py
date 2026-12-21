"""As-of and dependency checks independent of the measured release."""

from dataclasses import replace
import unittest

from fleet_baseline import baseline
from fleet_cases import DUE, interlocked
from fleet_follow import index, labor_rows, trace
from shift_cycle import Assignment, Completion, Cut, Frozen, compare, freeze


class FollowTests(unittest.TestCase):
    def setUp(self):
        self.plan = Frozen(
            Cut(DUE, (("first", "A"), ("verify", "B"), ("other", "A"))),
            DUE + 480,
            (
                Assignment(
                    "first", "A", "T", ("P",), DUE, DUE + 60, True, bemsids=("SIM-1",)
                ),
                Assignment(
                    "verify",
                    "B",
                    "Q",
                    ("S",),
                    DUE + 60,
                    DUE + 90,
                    False,
                    bemsids=("SIM-2",),
                ),
                Assignment(
                    "other",
                    "A",
                    "T",
                    ("P",),
                    DUE + 180,
                    DUE + 240,
                    False,
                    bemsids=("SIM-1",),
                ),
            ),
            "materials",
        )
        self.close = Cut(
            DUE + 480,
            (("verify", "B"),),
            (
                Completion("first", "A", DUE + 54, DUE + 105),
                Completion("other", "A", DUE + 205, DUE + 480),
            ),
        )

    def see(self, minute, **kw):
        return labor_rows(
            self.plan, DUE + minute, self.close, (), {"verify": ("first",)}, **kw
        )

    def test_reports_cannot_rewrite_prior_progress(self):
        frozen_id = self.plan.id
        self.assertEqual(self.see(0)["due"], 0)
        early = self.see(104)
        self.assertEqual(early["due_unconfirmed"], 2)
        self.assertEqual(
            early["states"],
            {"Due unconfirmed": 1, "Check predecessor": 1, "Upcoming": 1},
        )
        self.assertEqual(early["items"][1]["waiting_for"], ["first"])
        self.assertIsNone(early["items"][0]["observed"])
        visible = self.see(105)
        self.assertEqual((visible["confirmed"], visible["earned_minutes"]), (1, 60))
        self.assertEqual(visible["items"][1]["state"], "Due unconfirmed")
        provisional = self.see(479, team="T")
        self.assertEqual((provisional["planned"], provisional["confirmed"]), (2, 1))
        self.assertFalse(provisional["closed"])
        self.assertIsNone(provisional["score"])
        closed = self.see(480)
        self.assertEqual(closed["states"], {"Completed": 2, "Still open": 1})
        self.assertEqual((closed["earned_minutes"], closed["score"]), (120, 80.0))
        self.assertEqual(self.see(480, team="T")["score"], 100.0)
        self.assertEqual(self.see(480, team="Q")["score"], 0.0)
        self.assertEqual(self.see(104), early)
        self.assertEqual(self.plan.id, frozen_id)

    def test_scoped_progress_keeps_external_evidence_and_pools_minutes(self):
        self.assertEqual(
            self.see(104, members={"Q"})["items"][0]["waiting_for"], ["first"]
        )
        self.assertEqual(
            self.see(105, members={"Q"})["items"][0]["state"], "Due unconfirmed"
        )
        self.assertEqual(self.see(480, members={"Q", "T"})["score"], 80.0)
        self.assertEqual(self.see(480, members={"T"})["score"], 100.0)
        self.assertEqual(self.see(480, members={"Q"})["score"], 0.0)
        with self.assertRaises(ValueError):
            self.see(480, members={"other"})
        with self.assertRaises(ValueError):
            self.see(480, team="T", members={"Q"})

    def test_queue_separates_review_from_the_frozen_sequence(self):
        from fleet_follow import interventions

        def row(name, slack=0, state="Due unconfirmed", protected=False):
            return dict(
                job=name,
                aircraft=name.split("-")[0],
                end="2031-01-02T14:00Z",
                slack_minutes=slack,
                training_minutes=120,
                protected=protected,
                state=state,
            )

        rows = [
            row("A"),
            row("B"),
            row("C"),
            row("D"),
            row("B-2"),
            row("D-pin", protected=True),
            row("A-wait", 300, state="Blocked"),
            row("B-done", state="Completed"),
            row("A-free", 120),
            row("A-short", 119),
            row("B-unknown", None),
        ]
        before = [r["job"] for r in rows]
        prices = dict(A=81, B=210, C=None, D=0)
        self.assertEqual(interventions(rows, prices), len(rows) - 1)
        self.assertEqual([r["job"] for r in rows], before)
        self.assertEqual(
            [
                r["job"]
                for r in sorted(
                    [x for x in rows if x["review_order"] is not None],
                    key=lambda x: x["review_order"],
                )
            ],
            [
                "D-pin",
                "A-wait",
                "C",
                "B",
                "B-2",
                "A",
                "D",
                "B-unknown",
                "A-short",
                "A-free",
            ],
        )
        self.assertIsNone(rows[2]["delay_480"])
        self.assertEqual(rows[3]["delay_480"], 0)
        self.assertIsNone(rows[7]["review_order"])
        self.assertEqual(rows[1]["delay_480"], rows[4]["delay_480"])
        self.assertEqual(prices, dict(A=81, B=210, C=None, D=0))

    def test_wrong_aircraft_missing_adjacent_or_mismatched_closure(self):
        foreign = replace(self.close, done=(replace(self.close.done[0], aircraft="B"),))
        with self.assertRaises(ValueError):
            labor_rows(self.plan, DUE + 150, foreign, (), {})
        unknown = labor_rows(self.plan, DUE + 480, foreign, (), {})
        self.assertEqual(unknown["states"]["Unresolved"], 2)
        self.assertIsNone(unknown["score"])
        self.assertFalse(
            labor_rows(self.plan, DUE + 479, None, (), {})["has_following"]
        )
        with self.assertRaisesRegex(ValueError, "unavailable"):
            labor_rows(self.plan, DUE + 480, None, (), {})
        with self.assertRaisesRegex(ValueError, "adjacent"):
            labor_rows(self.plan, DUE, replace(self.close, at=DUE + 481), (), {})
        with self.assertRaisesRegex(ValueError, "team"):
            self.see(0, team="unknown")
        with self.assertRaisesRegex(ValueError, "Outside"):
            self.see(481)
        check = compare(self.plan, self.close)
        self.assertEqual(self.see(480, closure=check), self.see(480))
        with self.assertRaisesRegex(ValueError, "receipt"):
            self.see(480, closure=dict(check, score=100))

    def test_part_shortage_distinct_from_unposted_progress(self):
        late = [{"job": "first", "active": True, "id": "ET", "name": "material"}]
        record = labor_rows(self.plan, DUE + 100, self.close, late, {})["items"][0]
        self.assertEqual((record["state"], record["etracs"]), ("Blocked", ["ET"]))

    def test_outside_dependency_can_have_only_confirmation_evidence(self):
        from model import Edge

        case = interlocked()
        jobs = dict(case.jobs)
        jobs["B"] = replace(jobs["B"], parents=(Edge("outside"),))
        case = replace(case, jobs=jobs, completed={"outside": (DUE - 50, DUE - 5)})
        plan = baseline(case)
        ctx = index(case, plan, freeze(case, plan, case.cutoff + 480))
        (node,) = trace(ctx, "B")["predecessors"]
        self.assertEqual(node["state"], "Confirmed completion")
        self.assertFalse(node["traversable"])
        self.assertIsNone(node["aircraft"])
        self.assertIsNotNone(node["end"])

    def test_cross_aircraft_crew_tool_and_concurrency(self):
        case = interlocked(blocked=True)
        plan = baseline(case)
        frozen = freeze(case, plan, case.cutoff + 480)
        ctx = index(case, plan, frozen)
        self.assertEqual(ctx.blockers, {"A-close": ("A-witness", "B")})
        self.assertEqual(trace(ctx, "A-witness")["predecessors"][0]["relation"], "SAME")
        job = trace(ctx, "A-close")
        self.assertEqual([r["aircraft"] for r in job["predecessors"]], ["A", "B"])
        self.assertEqual(
            (job["team"], job["tool"], job["requirements"]),
            ("shop", "fixture", [["fit"]]),
        )
        self.assertEqual(trace(ctx, "B")["successors"][0]["job"], "A-close")
        self.assertEqual(
            trace(ctx, "D")["parts"], [{"part": "unreceived", "received": False}]
        )
        self.assertIsNone(trace(ctx, "D")["node"]["line_number"])
        impact = dict(job="D", id="unreceived", active=True, line_number="0099")
        self.assertEqual(
            trace(index(case, plan, frozen, [impact]), "D")["node"]["line_number"],
            "0099",
        )
        with self.assertRaisesRegex(ValueError, "disagree"):
            index(case, plan, frozen, [dict(impact, active=False)])
        with self.assertRaises(ValueError):
            trace(ctx, "missing")
