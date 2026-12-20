"""Counterfactual forecasts never displace an unaffected shift assignment."""

import unittest
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from demo_shifts import SHIFTS, bundle
from model import Plan
from planner import solve
from sensitivity import compare, evaluate_misses
from workspace import App


class SensitivityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.app = App(Path(tmp.name) / "miss.db")

    def test_missed_soi_isolated_and_cost_bounded(self):
        original = deepcopy(self.app.data)
        for shift, n in zip(SHIFTS, (52, 45, 28, 13), strict=True):
            app = self.app.view(shift)
            before = deepcopy(app.data["frozen"])
            results = app.read("/api/v1/miss-impact", {})
            self.assertEqual(results["plan_id"], before["id"])
            lead = {a["soi"] for a in before["assignments"]}
            pins = {a["soi"] for a in before["assignments"] if a["protected"]}
            self.assertEqual(len(results["items"]), n)
            self.assertEqual({r["soi"] for r in results["items"]}, lead)
            for r in results["items"]:
                self.assertLessEqual(set(r["deferred"]), lead)
                self.assertEqual(len(r["deferred"]) + r["unaffected"], n)
                self.assertIsNone(r["fleet_delta"])
                if r["soi"] in pins:
                    self.assertFalse(r["verified"])
                    self.assertEqual(r["outcome"], "Protected commitment")
                    self.assertIn(r["soi"], r["protected"])
                else:
                    self.assertTrue(r["verified"])
                    self.assertTrue(pins.isdisjoint(r["deferred"]))
                    if r["release"] is None:
                        self.assertIsNone(r["target_delta"])
            self.assertEqual(before, app.read("/api/v1/baseline", {}))
        self.assertEqual(original, self.app.data)

    def test_interpretation_and_scope(self):
        report = self.app.read("/api/v1/miss-impact", dict(soi="WO-4120"))
        (item,) = report["items"]
        self.assertEqual(item["deferred"], ["WO-4120", "WO-4123", "WO-4126"])
        self.assertEqual(item["unaffected"], 49)
        self.assertEqual((item["delay_minutes"], item["target_delta"]), (480, 3360))
        self.assertEqual((item["priced"], item["fleet_size"]), (5, 12))
        self.assertIsNone(item["fleet_delta"])
        self.assertEqual(item["largest_increase"]["aircraft"], "AC-202")
        rows = self.app.read("/api/v1/miss-impact", dict(level="mbu", unit="Assembly"))[
            "items"
        ]
        self.assertEqual(len(rows), 30)
        for r in rows:
            self.assertEqual(self.app.net.jobs[r["soi"]]["mbu"], "Assembly")
        for q in (
            dict(soi="WO-4101"),
            dict(soi="unknown"),
            dict(soi="WO-4120", level="team", unit="Quality"),
        ):
            with self.assertRaises(ValueError):
                self.app.read("/api/v1/miss-impact", q)
        for key, expected in (
            ("WO-4120", "+3,360 units"),
            ("WO-4101", "outside"),
            ("WO-4100", "Protected"),
        ):
            reply = self.app.write(
                "/api/v1/ask", dict(question=f"What if {key} slips?", elapsed=470)
            )
            self.assertIn(expected, reply["answer"])
            self.assertEqual(reply["asof"], self.app.data["cutoff"])
            self.assertIn(key, reply["links"])

    def test_bad_baseline_or_corrupt_recovery_rejected(self):
        c, _, _, p, sequence = bundle("day")
        frozen = sequence[-1]
        with self.assertRaisesRegex(ValueError, "differs"):
            evaluate_misses(c, p, replace(frozen, assignments=frozen.assignments[:-1]))
        with patch("sensitivity.solve", return_value=p):
            with self.assertRaises(ValueError):
                evaluate_misses(c, p, frozen)

    def test_no_special_treatment_for_incomplete_coverage(self):
        p = Plan([], {}, {"A": 0, "B": 20}, {"A": 0, "B": 60})
        q = replace(p, finish={"A": 5, "B": 15}, penalties={"A": 5, "B": 45})
        self.assertEqual(compare(p, q, "A")["fleet_delta"], -10)
        x = compare(
            p,
            replace(q, finish={"A": 5, "B": None}, penalties={"A": 5, "B": None}),
            "A",
        )
        self.assertEqual(x["outcome"], "Release at risk")
        self.assertIsNone(x["fleet_delta"])
        self.assertEqual(x["lost"], ["B"])
        self.assertEqual(x["target_delta"], 5)
        self.assertIsNone(x["effects"][1]["delta"])

    def test_new_protected_downstream_booking_precludes_miss(self):
        c, _, _, p, sequence = bundle("day")
        b = next(x for x in p.work if x.key == "WO-4123")
        c = replace(c, locks=c.locks + (b,))
        # The original source still must verify before evaluating any missed work.
        from shift_cycle import freeze

        alt = solve(c)
        frozen = freeze(c, alt, sequence[-1].until)
        result = evaluate_misses(c, alt, frozen)["WO-4120"]
        self.assertFalse(result["verified"])
        self.assertIn("WO-4123", result["protected"])
