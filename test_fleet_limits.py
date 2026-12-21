"""Bound presentation checks using a historical frozen study and small integers."""

from copy import deepcopy
import json
from pathlib import Path
import unittest

from fleet_limits import limits, join, summarize
from fleet_quality import table
from fleet_study_view import checked_limits
from workload import digest, encode


def row(cost, unknown=False):
    return dict(
        inputs=dict(normalized="same input"),
        known_finished=["A", "B"],
        known_priced=["A"] if unknown else ["A", "B"],
        finishes=dict(A=10, B=20),
        blocked_keys=[],
        subtotal=cost,
        penalty=None if unknown else cost,
    )


class Arithmetic(unittest.TestCase):
    def test_round_the_gap_up_but_share_down(self):
        choice = limits(row(6), row(5), 3)
        self.assertEqual(
            choice,
            dict(
                full=True,
                lower=3,
                remaining=2,
                upper_bp=6667,
                baseline_total=6,
                reduction=1,
                captured_bp=3333,
            ),
        )
        self.assertEqual(limits(row(4), row(2), 2)["captured_bp"], 10000)
        self.assertIsNone(limits(row(3), row(3), 3)["captured_bp"])
        zero = limits(row(1), row(0), 0)
        self.assertIsNone(zero["upper_bp"])
        self.assertEqual(zero["captured_bp"], 10000)
        self.assertIsNone(summarize([choice, zero])["worst_bp"])

    def test_partial_amount_excluded_even_if_larger(self):
        whole = limits(row(6), row(5), 3)
        part = limits(row(90, True), row(80, True), 50)
        self.assertEqual(
            part,
            dict(
                full=False,
                lower=50,
                remaining=30,
                upper_bp=6000,
                baseline_total=None,
                reduction=None,
                captured_bp=None,
            ),
        )
        self.assertEqual(
            summarize([whole, part]),
            dict(
                full=1,
                partial=1,
                ratios=1,
                max_remaining=2,
                worst_bp=6667,
                minimum_captured_bp=3333,
            ),
        )
        self.assertEqual(
            summarize([part]),
            dict(
                full=0,
                partial=1,
                ratios=0,
                max_remaining=None,
                worst_bp=None,
                minimum_captured_bp=None,
            ),
        )

    def test_reject_mismatched_unknowns_denominators_and_false_claims(self):
        for before, after, lower in (
            (row(5), row(4), -1),
            (row(5), row(4), 5),
            (row(5), row(6), 3),
            (row(5), row(4), True),
            (row(5), row(4) | dict(penalty=3), 3),
            (row(5), row(4, True), 3),
            (row(5, True), row(4, True) | dict(known_priced=["B"]), 3),
            (row(5, True), row(4, True) | dict(finishes=dict(A=10, B=20, C=None)), 3),
            (row(5), row(4) | dict(blocked_keys=["different"]), 3),
            (row(5), row(4) | dict(inputs={"normalized": "late correction"}), 3),
        ):
            with self.subTest(after=after, lower=lower), self.assertRaises(ValueError):
                limits(before, after, lower)


class Stored(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(__file__).parent / "evidence" / "second-study"

        def load(name):
            return json.loads((base / f"fleet-{name}.json").read_bytes())

        cls.doc = load("heldout")
        cls.verdict = load("decision")
        cls.verdict["reports"] = dict(heldout=cls.verdict["reports"]["heldout"])
        cls.saved = load("prices-heldout")
        # The original v2 release has the proof fields but no display statistics.
        # Derive these in memory only. Keep the archived bytes unchanged.
        for item in cls.saved["items"]:
            by_method = {
                r["method"]: r for r in cls.doc["rows"] if r["scene"] == item["scene"]
            }
            item["limits"] = limits(
                by_method["baseline"],
                by_method[cls.verdict["selected"]],
                item["covered_bound"],
            )
        cls.published = table([cls.saved])

    def test_bound_set_joins_all_seven_cutoffs(self):
        index, revision = checked_limits(
            [self.doc], self.verdict, [self.saved], self.published
        )
        self.assertEqual(revision, digest(encode([self.saved])))
        self.assertIn(revision, self.published)
        self.assertEqual(len(index), 7)
        self.assertEqual(summarize(list(index.values()))["full"], 5)
        self.assertIsNone(index["heldout", "busy"]["captured_bp"])
        self.assertIsNone(index["heldout", "late"]["baseline_total"])

    def test_reject_edited_or_substituted_proof_even_with_regenerated_table(self):
        for path, value in (
            (("forecast",), "changed"),
            (("normalized",), "changed"),
            (("eligible",), 50),
            (("priced",), []),
            (("penalty",), 42),
            (("subtotal",), 42),
            (("full_bound",), None),
            (("upper_bp",), 0),
            (("cycle_bound",), 1),
            (("suffix", "lower"), 10**10),
            (("certificate", "lower"), -1),
            (("limits", "captured_bp"), 10000),
        ):
            doc = deepcopy(self.saved)
            target = doc["items"][0]
            for part in path[:-1]:
                target = target[part]
            self.assertNotEqual(target[path[-1]], value)
            target[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                join(self.doc["rows"], self.verdict["selected"], doc["items"])

    def test_full_proof_bytes_and_study_identity_checked(self):
        for key in ("suite", "method", "receipts", "trade"):
            changed = self.saved | {key: "foreign"}
            with self.subTest(key=key), self.assertRaises(ValueError):
                checked_limits([self.doc], self.verdict, [changed], table([changed]))
        altered = deepcopy(self.saved)
        altered["items"][0]["certificate"]["slopes"][0] += 1
        with self.assertRaises(ValueError):
            checked_limits([self.doc], self.verdict, [altered], self.published)
        with self.assertRaises(ValueError):
            checked_limits([self.doc], self.verdict, [], self.published)
        for items in (self.saved["items"][1:], self.saved["items"][::-1]):
            with self.assertRaises(ValueError):
                join(self.doc["rows"], self.verdict["selected"], items)
        with self.assertRaises(ValueError):
            checked_limits(
                [self.doc | {"git": "stale"}],
                self.verdict,
                [self.saved],
                self.published,
            )


if __name__ == "__main__":
    unittest.main()
