"""Guard exact comparisons on mixed calendars, dependencies and shared resources."""

import json
from pathlib import Path
import unittest

from experiments.coupled import DEVELOPMENT, HELD, evaluate, summarize

ROOT = Path(__file__).with_name("evidence")


class CoupledTests(unittest.TestCase):
    def test_sealed_cases_and_gaps(self):
        for label, seeds in (
            ("dev", DEVELOPMENT),
            ("held", HELD),
            ("challenge", range(3001, 3025)),
            ("validation", range(4001, 4025)),
        ):
            doc = json.loads((ROOT / f"fleet-coupled-{label}.json").read_bytes())
            self.assertEqual([r["seed"] for r in doc["rows"]], list(seeds))
            self.assertEqual(summarize(doc["rows"]), doc["summary"])
            for r in doc["rows"]:
                with self.subTest(seed=r["seed"]):
                    partial = not r["seed"] % 4
                    self.assertEqual(
                        r["status"], "EXHAUSTED_WITH_UNKNOWNS" if partial else "OPTIMAL"
                    )
                    self.assertEqual(r["optimum"] is None, partial)
                    self.assertGreater(r["feasible"], 0)
                    self.assertLessEqual(r["resource_bound"], r["covered_optimum"])
                    for result in r["results"].values():
                        self.assertTrue(result["verified"])
                        if partial or not result["comparable"]:
                            self.assertIsNone(result["full_gap"])
                        else:
                            self.assertEqual(
                                result["full_gap"], result["total"] - r["optimum"]
                            )
                        if result["comparable"]:
                            self.assertEqual(
                                result["covered_gap"],
                                result["subtotal"] - r["covered_optimum"],
                            )
                            self.assertGreaterEqual(result["covered_gap"], 0)
                        else:
                            self.assertIsNone(result["covered_gap"])
                            self.assertTrue(
                                any(
                                    result[k]
                                    for k in (
                                        "lost_price",
                                        "lost_finish",
                                        "gained_price",
                                        "gained_finish",
                                    )
                                )
                            )
                    if r["seed"] in (91, 1104, 3001, 4001):
                        self.assertEqual(json.loads(json.dumps(evaluate(r["seed"]))), r)

    def test_unlike_scopes_stay_out_of_summary(self):
        sample = evaluate(92)
        candidate = sample["results"]["search"]
        self.assertIsNone(candidate["full_gap"])
        candidate.update(covered_gap=None, comparable=False, lost_price=["A"])
        report = summarize([sample])["search"]
        self.assertEqual(
            (report["full"], report["partial"], report["unmatched"]), (0, 0, 1)
        )
        self.assertIsNone(report["worst_gap"])
        self.assertIsNone(report["worst_subtotal_gap"])
