"""Protect paired engine trials and the retained failures against relabeling."""

from copy import deepcopy
import unittest
from experiments.review import (
    ROOT,
    CONTROLS,
    controls,
    engines,
    read,
    report,
    restarts,
    settings,
)


class EngineEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = controls(CONTROLS)

    def test_review_replays_without_an_optimization_engine(self):
        result = report()
        self.assertEqual(result, (ROOT.parent / "ENGINE_DECISION.md").read_text())
        self.assertEqual(result.count("|Limit|"), 2)
        self.assertIn("|cp-sat-lp|8 / 16|8|", result)
        self.assertIn("|highs|15 / 16|1|", result)

    def test_a_limited_engine_receives_no_credit(self):
        rows = read("solver-windows")
        for fault in (
            "engine",
            "seconds",
            "source",
            "verified",
            "workers",
            "fingerprint",
            "limit",
            "loss",
            "repeat",
            "radius",
            "objective",
        ):
            changed = deepcopy(rows)
            t = changed[1]
            if fault == "engine":
                t["engine"] = "highs"
            if fault == "seconds":
                t["seconds"] = -1
            if fault == "source":
                t["source"] = "different"
            if fault == "verified":
                t["verified"] = False
            if fault == "workers":
                t["setup"]["workers"] = 2
            if fault == "fingerprint":
                t["fingerprint"][0] = "0" * 64
            if fault == "limit":
                t["changed"] = t["window"]["changed"] = 1
            if fault == "loss":
                changed.pop()
            if fault == "repeat":
                t["repeat"] = 1
            if fault == "radius":
                t["radius"] = 2
            if fault == "objective":
                changed[0]["covered_decrease"] += 1
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                engines(changed, "cp-sat", self.base, {}, {})

    def test_do_not_turn_a_partial_start_into_fleet_savings(self):
        rows = read("closeout-restart")
        busy = next(r for r in rows if r["scene"] == "busy")
        busy["total"] = busy["final"]
        with self.assertRaises(ValueError):
            restarts(rows, self.base)
        early = read("closeout-r2-24")
        failed = next(r for r in early if r["status"] == "LIMIT")
        failed["after_subtotal"] -= 100
        with self.assertRaises(ValueError):
            settings("r2-24", early, self.base)
