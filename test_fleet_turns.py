"""Discriminating cases too large for the frozen permutation shortcut."""

import json
from importlib.util import find_spec
from pathlib import Path
import unittest

from experiments.turns import DEVELOPMENT, VALIDATION, draw, evaluate, report
from fleet_search import METHODS, SearchPolicy

HOME = Path(__file__).with_name("evidence")


class TurnTests(unittest.TestCase):
    def test_mixed_protected_and_joint_release_controls(self):
        self.assertFalse(set(DEVELOPMENT) & set(VALIDATION))
        for seed in DEVELOPMENT:
            c = draw(seed)
            self.assertGreater(len(c.rows), 5)
            self.assertGreater(len(c.jobs), SearchPolicy().exact_jobs)
            self.assertEqual(c.locks[0].key, "F")
            linked = [j for j in c.jobs.values() if j.roles == ("quality",)]
            self.assertEqual(len(linked), 2)
            self.assertTrue(
                all(
                    len(j.parents) == 2
                    and c.jobs[j.parents[1].parent].aircraft != j.aircraft
                    for j in linked
                )
            )

    def test_oracle_coverage_and_gaps(self):
        for name, seeds in (("dev", DEVELOPMENT), ("validation", VALIDATION)):
            d = json.loads((HOME / f"fleet-turns-{name}.json").read_bytes())
            self.assertEqual([r["seed"] for r in d["rows"]], list(seeds))
            self.assertEqual(report(d["rows"]), d)
            for row in d["rows"]:
                partial = row["seed"] % 4 == 0
                self.assertEqual(
                    row["status"], "EXHAUSTED_WITH_UNKNOWNS" if partial else "OPTIMAL"
                )
                self.assertEqual(row["optimum"] is None, partial)
                self.assertGreater(row["feasible"], 0)
                self.assertEqual(set(row["results"]), set(METHODS))
                for item in row["results"].values():
                    self.assertTrue(item["verified"])
                    self.assertTrue(item["comparable"])
                    self.assertEqual(
                        item["covered_gap"], item["subtotal"] - row["covered_optimum"]
                    )
                    self.assertGreaterEqual(item["covered_gap"], 0)
                    self.assertEqual(item["status"], "VERIFIED")
                    if partial:
                        self.assertIsNone(item["total"])
                        self.assertIsNone(item["full_gap"])
                    else:
                        self.assertEqual(item["total"], item["subtotal"])
                        self.assertEqual(item["full_gap"], item["covered_gap"])
                for left, right in zip(METHODS, METHODS[1:]):
                    self.assertLessEqual(
                        row["results"][right]["subtotal"],
                        row["results"][left]["subtotal"],
                    )

    @unittest.skipUnless(find_spec("scipy"), "The fifth method needs local SciPy")
    def test_denominator_is_the_true_exact_solution(self):
        for seed in (711, 712):
            sample = evaluate(seed)
            base = sample["results"]["baseline"]
            close = sample["results"]["closeout"]
            self.assertEqual(close["covered_gap"], 0)
            self.assertEqual(sample["results"]["restart"]["covered_gap"], 0)
            self.assertGreater(base["covered_gap"], 0)
            self.assertEqual(sample["optimum"] is None, seed == 712)
