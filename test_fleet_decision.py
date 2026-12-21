"""Reproduce the public decision and reject unpaired or mislabeled trials."""

from copy import deepcopy
import json
from pathlib import Path
import unittest

from fleet_decision import change, decision
from fleet_evaluation import evaluate, tables
from fleet_source import SUITES

ROOT = Path(__file__).parent
EVIDENCE = ROOT / "evidence"


def load(name):
    return json.loads((EVIDENCE / f"fleet-{name}.json").read_bytes())


class DecisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.docs = [load(n) for n in SUITES]
        cls.refresh = load("refresh")

    def test_reproduces(self):
        current = decision(self.docs)
        self.assertEqual(current, load("decision"))
        study = evaluate(self.docs, self.refresh)
        self.assertEqual(study, load("evaluation"))
        self.assertEqual(
            tables(self.docs, current, study), (ROOT / "FLEET_DECISION.md").read_text()
        )
        winner = current["table"][current["selected"]]
        self.assertEqual(winner["verified"], 21)
        self.assertEqual(winner["all_cases"]["full"]["cases"], 15)
        self.assertEqual(winner["all_cases"]["partial"]["cases"], 6)
        for group in ("full", "partial"):
            self.assertEqual(winner["all_cases"][group]["losses"], 0)
        self.assertEqual(study["preferred_path"]["cycles"], 15)
        self.assertTrue(
            all(r["board"]["high"] <= 900 for r in study["controlled_refresh"].values())
        )

    def test_projection_churn_and_display_receipts(self):
        study = evaluate(self.docs, self.refresh)
        for suite, rows in study["views"].items():
            previous = None
            for scene, row in rows.items():
                with self.subTest(suite=suite, scene=scene):
                    paired = row["compared_with_control"]
                    self.assertEqual(
                        sum(paired[k] for k in ("kept", "changed", "added")),
                        row["assigned"],
                    )
                    self.assertGreaterEqual(paired["kept"], row["protected"])
                    if previous is None:
                        self.assertIsNone(row["churn"])
                        self.assertIsNone(row["previous"])
                    else:
                        motion = row["churn"]
                        self.assertEqual(
                            motion["kept"] + motion["changed"] + motion["removed"],
                            previous["projected"],
                        )
                        self.assertEqual(
                            motion["kept"] + motion["changed"] + motion["added"],
                            row["assigned"],
                        )
                        self.assertGreaterEqual(motion["kept"], row["protected"])
                        self.assertEqual(
                            row["previous"]["planned"], previous["assigned"]
                        )
                    previous = row
        for mode, result in study["controlled_refresh"].items():
            self.assertEqual(result["fallbacks"], int(mode != "full"))
            self.assertEqual(len(result["slowest"]["stages"]), 8)
            self.assertEqual(
                result["slowest"]["stages"][-2]["elapsed"], result["board"]["high"]
            )

    def test_matched_identity_and_search_budget(self):
        duplicate = deepcopy(self.docs[0])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            decision([self.docs[0], duplicate])
        with self.assertRaisesRegex(ValueError, "held-out"):
            decision(self.docs[::2])
        bad = deepcopy(self.docs[1])
        bad["policy"]["rank_window"] += 1
        with self.assertRaises(ValueError):
            decision([self.docs[0], bad])
        bad = deepcopy(self.refresh)
        bad["source"] = "3" * 64
        with self.assertRaises(ValueError):
            evaluate(self.docs, bad)
        with self.assertRaises(ValueError):
            change(self.docs[0]["rows"][0], self.docs[1]["rows"][0])

    def test_regression_is_not_an_average(self):
        current = decision(self.docs)
        prior = "baseline"
        for key, stats in current["table"].items():
            if key == "baseline":
                continue
            c = stats["challenge"]
            self.assertEqual(c["incumbent"], prior)
            if c["upgrade"]:
                self.assertGreater(c["held_out"]["full"]["wins"], 0)
                for group in ("full", "partial"):
                    self.assertEqual(c["all_cases"][group]["worst_regression"], 0)
                prior = key
        self.assertEqual(prior, current["selected"])

    def test_small_development_and_heldout_are_distinct(self):
        dev, held = load("small-dev"), load("small-heldout")
        self.assertEqual(dev[:5], held[:5])
        self.assertFalse(
            set(x["case"] for x in dev[5:]) & set(x["case"] for x in held[5:])
        )
        self.assertEqual(len(held[5:]), 20)
        for x in dev + held[5:]:
            if x["case"] == "unknown":
                self.assertIsNone(x["optimum"])
                self.assertIsNone(x["results"]["bounded_without_oracle"]["gap"])
            else:
                self.assertEqual(x["status"], "OPTIMAL")
                self.assertEqual(x["results"]["bounded_without_oracle"]["gap"], 0)
