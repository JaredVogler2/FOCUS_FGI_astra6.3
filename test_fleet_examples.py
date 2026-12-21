"""Small report ties economics to independently checked assignments."""

from copy import deepcopy
import unittest
from fleet_examples import HOME, METHODS, read, report, values


class SmallEvidence(unittest.TestCase):
    def test_published_economics(self):
        body = report()
        self.assertEqual(body, (HOME.parent / "FLEET_EXAMPLES.md").read_text())
        self.assertIn("|Six aircraft|3,600|2,925|+75|-750|-675|B|", body)
        self.assertIn("|1,050|375|+75|-750|-675|B|", body)
        self.assertIn("|375|1,050|+750|-75|+675|A|", body)

    def test_no_unknowns_as_free_or_limits_as_proofs(self):
        rows = read("turns-validation")["rows"]
        partial = next(r for r in rows if r["optimum"] is None)
        for target, field, datum in [
            ("oracle", "status", "LIMIT"),
            ("oracle", "optimum", 0),
            ("oracle", "feasible", 0),
            ("oracle", "resource_bound", 10**12),
            ("closeout", "total", 0),
            ("delay", "full_gap", 0),
            ("search", "status", "LIMIT"),
            ("capacity", "lost_price", ["D"]),
            ("baseline", "lost_finish", ["A"]),
            ("restart", "verified", False),
            ("restart", "comparable", False),
            ("restart", "covered_gap", -1),
        ]:
            altered = deepcopy(partial)
            record = altered if target == "oracle" else altered["results"][target]
            record[field] = datum
            with (
                self.subTest(target=target, field=field),
                self.assertRaises(ValueError),
            ):
                values([altered], METHODS, False)
