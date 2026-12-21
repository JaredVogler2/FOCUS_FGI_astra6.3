"""A shift is one accepted run. Checks reject incomplete or mixed histories."""

from copy import deepcopy
import json
from pathlib import Path
from statistics import median
from unittest import TestCase

from fleet_source import SCENES
from run_times import describe, explain, history, timing


class Example:
    def __init__(self, doc):
        self.run_info = describe(doc)
        self.size = doc["size"]
        self.selected = "restart"
        self.rows = {r["scene"]: r for r in doc["rows"] if r["method"] == self.selected}

    def row(self, key):
        return self.rows[key]

    def identity(self, key):
        return {"plan_id": self.row(key)["plan_id"]}


class Timings(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(
            Path(__file__)
            .with_name("evidence")
            .joinpath("forward-mobile-smoke.json")
            .read_bytes()
        )

    def setUp(self):
        self.model = Example(self.doc)

    def test_end_to_end_includes_fallback_and_separates_other_cycles(self):
        data = history(self.model, "recovery")
        self.assertEqual(data["ordinary_count"], 5)
        self.assertEqual(data["passed_count"], 5)
        self.assertEqual(data["fallback_count"], 1)
        normal = []
        for row, scene in zip(data["runs"], SCENES, strict=True):
            raw = self.model.row(scene)
            self.assertEqual(row["plan_id"], raw["plan_id"])
            self.assertEqual(
                row["display_rows"], raw["next_shift"] + raw["appointments"]
            )
            self.assertEqual(row["fallback"], scene == "fallback")
            if scene not in ("initial", "recovery"):
                normal.append(raw["board_s"])
                self.assertTrue(row["passed"])
            else:
                self.assertIsNone(row["passed"])
        self.assertEqual(data["median_board_s"], median(normal))
        self.assertEqual(data["worst_board_s"], max(normal))
        self.assertEqual(data["worst_scene"], "late")
        self.assertIn("verified full rebuild", explain(self.model, "fallback"))

    def test_components_sum_to_measured_times_for_all_methods(self):
        self.assertEqual(len(self.doc["rows"]), 42)
        for r in self.doc["rows"]:
            phases = timing(r, 900)["phases"]
            self.assertEqual(len(phases), 8)
            self.assertAlmostEqual(phases[0]["seconds"], r["pull_s"])
            self.assertAlmostEqual(phases[1]["seconds"], r["solve_s"] - r["pull_s"])
            self.assertAlmostEqual(sum(p["seconds"] for p in phases[:-1]), r["board_s"])
            self.assertAlmostEqual(sum(p["seconds"] for p in phases), r["forecast_s"])
            self.assertTrue(all(p["seconds"] >= 0 for p in phases))

    def test_first_build_has_no_normal_statistic_or_future(self):
        data = history(self.model, "initial")
        self.assertEqual(len(data["runs"]), 1)
        self.assertEqual(data["ordinary_count"], 0)
        self.assertTrue(
            all(
                data[k] is None
                for k in ("median_board_s", "worst_board_s", "worst_scene")
            )
        )
        night = history(self.model, "quiet")["runs"][-1]
        self.assertEqual(night["credit_date"], "2031-01-02")
        self.assertTrue(night["cutoff"].startswith("2031-01-01T22:00"))
        self.model.rows["busy"] = dict(self.model.row("busy"), method="other")
        self.assertEqual(len(history(self.model, "quiet")["runs"]), 2)
        with self.assertRaises(ValueError):
            history(self.model, "busy")

    def test_miss_is_a_miss_not_an_exception(self):
        cut = deepcopy(self.model.row("fallback"))
        cut.update(board_s=901, forecast_s=909, within_900s=False)
        self.model.rows["fallback"] = cut
        data = history(self.model, "recovery")
        self.assertEqual((data["passed_count"], data["ordinary_count"]), (4, 5))
        self.assertEqual(data["worst_scene"], "fallback")
        self.assertFalse(data["runs"][-2]["passed"])
        self.assertIn("Missed", explain(self.model, "fallback"))

    def test_partial_or_contradictory_evidence_cannot_pass(self):
        for edit in [
            dict(display_rows=0),
            dict(verified=False),
            dict(preferences_preserved=False),
            dict(pre_pull_s=910),
            dict(incumbent_s=0),
            dict(crew_s=-1),
            dict(forecast_s=0),
            dict(ordinary=False),
            dict(desktop_s=float("inf")),
            dict(within_900s=False),
            dict(fallback_verified=None),
            dict(credit={}),
        ]:
            bad = dict(self.model.row("fallback"), **edit)
            with (
                self.subTest(modified=list(edit)),
                self.assertRaises((ValueError, AssertionError)),
            ):
                timing(bad, 900)
