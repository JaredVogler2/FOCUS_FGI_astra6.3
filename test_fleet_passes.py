"""Shifted release groups, intermediate witnesses and all-or-none acceptance."""

from copy import deepcopy
from dataclasses import asdict, replace
from importlib.util import find_spec
import unittest
from unittest.mock import patch

from audit_fleet import search_path
from experiments.turns import draw
from fleet_evaluation import pass_effects
from fleet_closeout_audit import movements, receipt
from fleet_dispatch import SearchLimit
from fleet_neighborhood import improve
from fleet_search import SearchPolicy, optimize
from test_fleet_closeout import record
from verify import verify


@unittest.skipUnless(find_spec("scipy"), "Requires the restricted integer solver")
class PassTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = SearchPolicy(
            close_cells=0, exact_jobs=0, close_width=6, close_passes=3
        )
        cls.c = draw(711)
        cls.base = optimize(cls.c, "capacity", policy=cls.policy).plan
        cls.answer = optimize(cls.c, "closeout", policy=cls.policy)
        cls.row = record(cls.c, cls.base, cls.answer)

    def validate(self, row):
        receipt(row, asdict(self.policy))
        movements(self.c, self.base, self.answer.plan, row, asdict(self.policy))

    def test_paired_releases_repriced_and_bookings_reconstructed(self):
        self.validate(self.row)
        result = self.row["trials"][-1]["details"]
        self.assertEqual([p["offset"] for p in result["passes"]], [0, 1, 0])
        self.assertEqual([p["total"] for p in result["passes"]], [24139, 23242, 23242])
        self.assertEqual(result["revisits"], 2)
        self.assertEqual(result["restored"], 0)
        self.assertEqual(result["moved"], 4)
        self.assertTrue(verify(self.c, self.answer.plan))

    def test_final_physical_plan_cannot_conceal_an_illegal_intermediate(self):
        for name in (
            "crew",
            "start",
            "order",
            "dropped",
            "extra",
            "reused",
            "time",
            "subtotal",
            "total",
            "boundary",
            "count",
            "revisits",
            "restored",
            "moved",
            "dispatch",
            "net",
            "fake-last",
        ):
            row = deepcopy(self.row)
            details = row["trials"][-1]["details"]
            steps = details["passes"]
            edits = steps[0]["edits"]
            if name == "crew":
                edits[0][2] = "unqualified"
            elif name == "start":
                edits[0][1] += 1
            elif name == "order":
                edits.reverse()
            elif name == "dropped":
                steps.pop()
            elif name == "extra":
                steps.append(deepcopy(steps[-1]))
            elif name == "reused":
                edits[1] = edits[0]
            elif name == "time":
                details["slices"][steps[0]["count"]]["lo"] += 1
            elif name in ("subtotal", "total", "count", "moved"):
                steps[0][name] += 1
            elif name == "boundary":
                steps[1]["offset"] = 0
            elif name in ("revisits", "restored"):
                details[name] += 1
            elif name == "dispatch":
                steps[0]["dispatch"]["kept"] += 1
            elif name == "net":
                details["moved"] -= 1
                details["same_time_reassigned"] += 1
            else:
                steps[-1]["edits"] = []
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.validate(row)

    def test_late_failure_discards_even_a_verified_first_improvement(self):
        for fault, status in (
            ("limit", "LIMIT"),
            ("fault", "FAILED"),
            ("corrupt", "FAILED"),
            ("late", "LIMIT"),
        ):
            seen, steps = [], []

            def checked(c, previous, **kwargs):
                if steps:
                    if fault == "limit":
                        raise SearchLimit
                    if fault == "fault":
                        raise ValueError("simulated second-pass failure")
                    if fault == "late":
                        return replace(steps[0], status="LIMIT")
                    return replace(
                        steps[0], plan=replace(previous, work=previous.work[1:])
                    )
                steps.append(improve(c, previous, **kwargs))
                return steps[0]

            with (
                self.subTest(fault=fault),
                patch("fleet_search.improve", side_effect=checked),
            ):
                answer = optimize(
                    self.c,
                    "closeout",
                    policy=self.policy,
                    on_verified=lambda name, plan: seen.append((name, plan)),
                )
                self.assertLess(steps[0].plan.total, self.base.total)
                self.assertEqual(answer.status, status)
                self.assertEqual(answer.plan, self.base)
                self.assertEqual(seen[-1][1], self.base)
                self.assertNotIn("closeout", [name for name, _ in seen])
                self.assertIsNone(answer.trials[-1].delta)
                self.assertTrue(verify(self.c, answer.plan))

    def test_partial_and_reset_grouping(self):
        for seed in (712, 714, 716, 720):
            c = draw(seed)
            ref = optimize(c, "capacity", policy=self.policy)
            p = optimize(c, "closeout", policy=self.policy)
            row = record(c, ref.plan, p)
            receipt(row, asdict(self.policy))
            movements(c, ref.plan, p.plan, row, asdict(self.policy))
            self.assertEqual(p.plan.total is None, seed % 4 == 0)
            if seed == 714:
                stages = row["trials"][-1]["details"]["passes"]
                self.assertEqual(stages[0]["moved"], 0)
                self.assertLess(stages[1]["total"], stages[0]["total"])

    def test_refresh_requires_the_same_intermediate_witnesses(self):
        original = search_path(self.row)
        shifted = deepcopy(self.row)
        trial = shifted["trials"][-1]
        trial["seconds"] += 0.5
        trial["details"]["slices"][0]["seconds"] += 0.5
        self.assertEqual(search_path(shifted), original)
        trial["details"]["passes"][0]["edits"][0][2] = "changed"
        self.assertNotEqual(search_path(shifted), original)
        self.assertEqual(search_path(self.row), original)
        partial = draw(712)
        p = optimize(partial, "closeout", policy=self.policy)
        rows = [self.row, record(partial, p.plan, p)]
        full = [p for p in pass_effects(rows) if p["scope"] == "full"]
        self.assertEqual([m["lower"] for m in full], [1, 1, 0])
        self.assertEqual(full[1]["mean_decrease"], 897)
        self.assertEqual(len(pass_effects(rows)), 6)

    def test_registration_and_compact_override(self):
        for limit in (0, -1, 7, 1.0, False):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                replace(self.policy, close_passes=limit)
        for offset in (0.0, -1, True, 2):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                improve(self.c, self.base, offset=offset, group=2)
        for policy in (
            replace(self.policy, close_passes=1),
            replace(self.policy, close_cells=512),
        ):
            p = optimize(self.c, "closeout", policy=policy)
            row = record(self.c, self.base, p)
            self.assertNotIn("passes", p.trials[-1].details)
            receipt(row, asdict(policy))
            movements(self.c, self.base, p.plan, row, asdict(policy))
