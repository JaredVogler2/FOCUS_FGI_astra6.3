"""The same seven ECD snapshots must yield the same 9k plans in all three modes."""

from copy import deepcopy
import json
from pathlib import Path
from unittest import TestCase

from fleet_evaluation import path
from fleet_source import SCENES
from forward_audit import audit, equivalent
from forward_decision import decision


class ArrivalRefresh(TestCase):
    @classmethod
    def setUpClass(cls):
        evidence = Path(__file__).parent / "evidence"
        cls.ordinary = json.loads((evidence / "forward-mobile-smoke.json").read_bytes())
        cls.refresh = json.loads((evidence / "forward-refresh-smoke.json").read_bytes())

    def test_plan_and_dates_reproduce_across_all_paths(self):
        a, b = self.ordinary, self.refresh
        # These pilots ran on different documentation revisions. Neither
        # result can be used to select an algorithm in the registered study.
        for key in (
            "size",
            "implementation",
            "policy",
            "budget",
            "source",
            "preference",
            "display",
            "zone",
        ):
            self.assertEqual(a[key], b[key], key)
        self.assertEqual(b["refresh_method"], "restart")
        self.assertEqual(b["size"], 9000)
        with self.assertRaises(ValueError):
            decision([a])
        expected, modes = audit(a), audit(b)
        for scene, controls, group in zip(SCENES, expected, modes, strict=True):
            self.assertEqual(set(group), {"full", "delta", "reuse"})
            for mode, actual in group.items():
                with self.subTest(scene=scene, mode=mode):
                    equivalent(controls["restart"], actual)
                    self.assertEqual(actual["scene"], scene)
                    self.assertTrue(actual["verified"])
                    self.assertEqual(actual["placed"], actual["inputs"]["open"])
                    self.assertFalse(actual["blocked"])
                    self.assertEqual(
                        len(actual["known_finished"]), len(actual["inputs"]["expected"])
                    )
                    self.assertEqual(actual["penalty"] is None, scene == "late")
                    self.assertEqual(
                        actual["inputs"]["fallback"],
                        scene == "fallback" and mode != "full",
                    )
                    if actual["inputs"]["fallback"]:
                        self.assertEqual(
                            actual["fallback_verified"],
                            group["full"]["inputs"]["normalized"],
                        )
                        self.assertTrue(actual["within_900s"])
                    if scene == "busy":
                        self.assertEqual(actual["penalty"], 1956337)
                        active = [
                            p for p in actual["availability"]["parts"] if p["capped"]
                        ]
                        self.assertEqual(
                            [(p["ecd"], p["used_at"]) for p in active],
                            [("2031-02-12", "2031-01-23T11:00+00:00")],
                        )
                    if scene == "late":
                        self.assertEqual(actual["subtotal"], 1720668)
                        self.assertIsNone(actual["paired"]["economics"]["total_change"])
        summary = path(b["rows"])
        self.assertEqual((summary["cycles"], summary["fallbacks"]), (15, 2))
        self.assertEqual(summary["board"]["high"], 42.38162)
        self.assertEqual(summary["forecast"]["high"], 43.15217)

    def test_a_fast_board_cannot_mask_changed_crew_forecast_or_cap(self):
        r = self.refresh["rows"][0]
        for field in (
            "plan_id",
            "crew_id",
            "availability_id",
            "board",
            "forecast",
            "cells",
        ):
            altered = deepcopy(r)
            altered[field] = "0" * 64
            with (
                self.subTest(field=field),
                self.assertRaisesRegex(ValueError, "Refresh paths disagree"),
            ):
                equivalent(r, altered)
        altered = deepcopy(self.refresh)
        fault = next(r for r in altered["rows"] if r["inputs"]["fallback"])
        fault["fallback_verified"] = None
        with self.assertRaises(ValueError):
            audit(altered)
        altered = deepcopy(self.refresh)
        fault = next(r for r in altered["rows"] if r["ordinary"])
        fault["board_s"] = 901.0
        with self.assertRaises(ValueError):
            audit(altered)
