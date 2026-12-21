"""Reconcile the registered ECD study without selecting on a partial subtotal."""

from copy import deepcopy
import json
from pathlib import Path
from unittest import TestCase

from fleet_source import FRESH, SUITES
from forward_audit import METHODS, MODES
from forward_decision import ROOT, decision, markdown, read, report
from forward_quality import claims, load


class FullForwardStudy(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.docs, cls.refresh = read()
        cls.verdict = report(cls.docs, cls.refresh)
        cls.held = next(d for d in cls.docs if d["suite"] == "heldout")

    def test_registered_schedule_coverage_and_pricing(self):
        verdict = self.verdict
        self.assertEqual(verdict, json.loads((ROOT / "decision.json").read_bytes()))
        self.assertEqual(
            markdown(verdict, self.held),
            Path(__file__).with_name("FORWARD_DECISION.md").read_text(),
        )
        self.assertEqual([d["suite"] for d in self.docs], list(SUITES))
        self.assertEqual(set(verdict["fresh"]), set(FRESH))
        self.assertEqual(verdict["label"], "best verified plan found")
        self.assertEqual(verdict["timed_paths"], 135)
        counts = verdict["coverage"]
        self.assertEqual(counts["eligible"], counts["finished"])
        self.assertEqual(counts["eligible"] - counts["priced"], 7)
        self.assertEqual(counts["open"], counts["placed"])
        self.assertEqual(counts["capped"], 7)
        chosen = verdict["selected"]
        for doc in self.docs:
            for r in doc["rows"]:
                with self.subTest(
                    suite=doc["suite"], scene=r["scene"], method=r["method"]
                ):
                    self.assertTrue(r["verified"])
                    self.assertEqual(r["placed"], r["inputs"]["open"])
                    self.assertFalse(r["blocked"])
                    self.assertEqual(
                        sorted(r["inputs"]["expected"]), sorted(r["known_finished"])
                    )
                    unknown = set(r["known_finished"]) - set(r["known_priced"])
                    self.assertEqual(
                        unknown, {"A26"} if r["scene"] == "late" else set()
                    )
                    if r["scene"] == "busy":
                        self.assertEqual(
                            (r["placed"], len(r["known_finished"])), (50000, 30)
                        )
                    if unknown:
                        self.assertIsNone(r["penalty"])
                        self.assertIsNone(r["paired"]["economics"]["total_change"])
                    else:
                        self.assertEqual(r["penalty"], sum(r["prices"].values()))
                    if r["ordinary"]:
                        self.assertTrue(r["within_900s"])
                        self.assertLessEqual(r["board_s"], 900)
                        self.assertLessEqual(r["board_s"], r["forecast_s"])
        self.assertEqual(self.refresh["refresh_method"], chosen)
        self.assertEqual(set(verdict["refresh"]), set(MODES))
        self.assertEqual(verdict["all_timing"]["cycles"], 117)
        self.assertEqual(verdict["all_timing"]["fallbacks"], 8)
        for mode, counts in verdict["refresh"].items():
            self.assertEqual(counts["cycles"], 5)
            self.assertEqual(counts["fallbacks"], int(mode != "full"))

    def test_dominance_against_each_previous_verified_incumbent(self):
        prior = "baseline"
        for method in METHODS:
            row = self.verdict["table"][method]
            self.assertEqual(
                (row["cuts"], row["verified"], row["timed_out"]), (19, 19, 0)
            )
            self.assertEqual(row["all_cases"]["full"]["cases"], 12)
            self.assertEqual(row["all_cases"]["partial"]["cases"], 7)
            if method == "baseline":
                continue
            changed = row["challenge"]
            self.assertEqual(changed["incumbent"], prior)
            dev = self.verdict["views"]["development"]["busy"]
            self.assertIsNotNone(dev["baseline"])
            if changed["upgrade"]:
                self.assertGreater(changed["held_out"]["full"]["wins"], 0)
                for item in ("full", "partial"):
                    self.assertEqual(changed["all_cases"][item]["losses"], 0)
                busy = {
                    r["method"]: r["penalty"]
                    for r in self.docs[0]["rows"]
                    if r["scene"] == "busy"
                }
                self.assertLess(busy[method], busy[prior])
                prior = method
        self.assertEqual(self.verdict["selected"], prior)

    def test_cannot_substitute_a_different_source_clock_or_mode(self):
        for field, value in (
            ("implementation", "0" * 64),
            ("git", "1" * 40),
            ("runtime", {}),
            ("size", 9000),
            ("source", self.docs[1]["source"]),
        ):
            first = dict(self.docs[0])
            first[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                decision([first, *self.docs[1:]])
        with self.assertRaises(ValueError):
            decision(self.docs[:-1])
        other = next(m for m in METHODS if m != self.verdict["selected"])
        with self.assertRaisesRegex(ValueError, "Unmatched refresh experiment"):
            report(self.docs, dict(self.refresh, refresh_method=other))

    def test_upper_gaps_are_limited_to_priced_coverage(self):
        method = self.verdict["selected"]
        for doc in self.docs:
            proof = load(ROOT / ("prices-" + doc["suite"] + ".json"))
            bounds = claims(doc, method, proof)
            self.assertEqual(set(bounds), set(doc["scenes"]))
            for scene, cell in bounds.items():
                self.assertEqual(cell["full"], scene != "late")
                if scene == "late":
                    self.assertIsNone(cell["reduction"])
                    self.assertIsNone(cell["captured_bp"])
                else:
                    self.assertLessEqual(
                        cell["upper_bp"] / 100, self.verdict["max_gap_pct"]
                    )
            broken = deepcopy(doc)
            r = next(r for r in broken["rows"] if r["method"] == method)
            r["forecast"] = "0" * 64
            with self.assertRaises(ValueError):
                claims(broken, method, proof)
