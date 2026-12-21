"""Check that the ECD method study cannot silently mix timelines, prices or clocks."""

from copy import deepcopy
import json
from statistics import mean
import unittest

from fleet_study_view import ROOT, METHODS, SUITES, FRESH, compare
from forward_release import get


class ForwardPairs(unittest.TestCase):
    """Archived pilot comparisons are tests of arithmetic only. No promotion."""

    @classmethod
    def setUpClass(cls):
        cls.docs = [
            json.loads((ROOT / f"forward-{label}.json").read_bytes())
            for label in ("pilot", "mobile-smoke")
        ]

    def test_sparse_workload(self):
        d = compare(self.docs, "restart", "development", "baseline", forward=True)
        self.assertEqual([r["scene"] for r in d["cases"]], ["busy", "late"])
        full, partial = d["cases"]
        self.assertEqual(full["capped"], 1)
        self.assertEqual(full["placed"], full["open"])
        self.assertGreater(full["conditional"], 0)
        self.assertEqual(partial["unknown_finish"], [])
        self.assertEqual(partial["unknown_price"], ["A26"])
        self.assertIsNone(partial["total_change"])
        for item in d["cases"]:
            delta = item["selected_subtotal"] - item["reference_subtotal"]
            self.assertEqual(delta, item["increases"] + item["decreases"])
            self.assertEqual(
                delta,
                sum(r["change"] for r in item["contributors"]["largest"])
                + item["contributors"]["other_change"],
            )
        for m in d["methods"]:
            self.assertEqual(m["full"]["cases"], 1)
            self.assertEqual(m["partial"]["cases"], 1)
            self.assertEqual(m["passed"], 2)
            for k in ("initial_max", "fallback_max", "recovery_max"):
                self.assertIsNone(m[k])
        self.assertEqual(
            next(m for m in d["methods"] if m["method"] == "restart")["mean"],
            full["selected"],
        )

    def test_complete_control_and_reference_changes(self):
        for ref in METHODS:
            d = compare(self.docs, "restart", "all", ref, forward=True)
            self.assertEqual(len(d["cases"]), 9)
            for m in d["methods"]:
                self.assertEqual(m["ordinary"], 7)
                for k in ("initial_max", "fallback_max", "recovery_max"):
                    self.assertGreater(m[k], 0)
            for case in d["cases"]:
                if ref == "restart":
                    self.assertEqual(
                        case["partial_change"]
                        if case["unknown_price"]
                        else case["total_change"],
                        0,
                    )
                self.assertEqual(len(case["availability_revision"]), 64)
                self.assertEqual(case["finished"], case["eligible"])

    def test_rejects_mixed_cases(self):
        for field in (
            "scenario",
            "scenes",
            "rows",
            "known_priced",
            "known_finished",
            "inputs",
        ):
            docs = deepcopy(self.docs)
            d = docs[0]
            row = next(r for r in d["rows"] if r["method"] == "baseline")
            if field == "scenario":
                d[field] = "arrivals"
            elif field == "scenes":
                d[field].reverse()
            elif field == "rows":
                d[field].append(row)
            elif field == "inputs":
                row[field]["normalized"] = "wrong"
            else:
                row[field].pop()
            with self.subTest(field=field), self.assertRaises(ValueError):
                compare(docs, "restart", "all", "baseline", forward=True)
        with self.assertRaises(ValueError):
            compare(self.docs, "restart", "all", "baseline")

    def test_bad_parameters(self):
        for p in (
            {"scene": "quiet"},
            {"timeline": "control"},
            {"cohort": "unknown"},
            {"against": "invalid"},
        ):
            with self.subTest(params=p), self.assertRaises(ValueError):
                get("outlook/study", p)


class PublishedForwardStudy(unittest.TestCase):
    def test_selected_cutoffs_and_revisions(self):
        d = get("outlook/study", {})
        self.assertEqual(d["timeline"], "outlook")
        self.assertEqual(d["scenario"], "synthetic-arrival-outlook")
        self.assertEqual({r["suite"] for r in d["cases"]}, set(SUITES))
        self.assertEqual(len(d["cases"]), 19)
        self.assertEqual((d["bounds"]["full"], d["bounds"]["partial"]), (12, 7))
        selected = next(v for v in d["methods"] if v["method"] == d["method"])
        self.assertEqual(
            selected["mean"],
            round(
                mean(r["selected"] for r in d["cases"] if r["selected"] is not None), 2
            ),
        )
        self.assertEqual(selected["passed"], 17)
        self.assertEqual(selected["full"]["losses"] + selected["partial"]["losses"], 0)
        self.assertEqual(len(d["refresh"]), 3)
        self.assertEqual(sum(t["ordinary"] for t in d["refresh"]), 15)
        for row in d["cases"]:
            self.assertEqual(row["open"], row["placed"])
            if row["suite"] == "heldout":
                shift = get("outlook", {"scene": row["scene"]})
                for key in (
                    "plan_id",
                    "availability_revision",
                    "revision",
                    "open",
                    "placed",
                    "quality",
                ):
                    self.assertEqual(row[key], shift[key])
                self.assertEqual(
                    row["conditional"], shift["availability"]["conditional_sois"]
                )
                self.assertEqual(row["frozen"], shift["next_shift"])
                self.assertEqual(row["selected_subtotal"], shift["subtotal"])
            if row["scene"] == "late":
                self.assertIsNone(row["total_change"])
                self.assertIsNone(row["quality"]["captured_bp"])
                self.assertEqual(row["unknown_price"], ["A26"])

    def test_why_a_lower_mean_did_not_qualify_for_this_release(self):
        study = get("outlook/study", {"against": "restart"})
        methods = {r["method"]: r for r in study["methods"]}
        self.assertEqual(study["method"], "closeout")
        cheaper = methods["closeout"]["mean"] - methods["restart"]["mean"]
        self.assertGreater(cheaper, 0)
        self.assertIn(f"{cheaper:,.2f} fewer units", study["selection_reason"])
        self.assertIn("tied Closeout search on all 3", study["selection_reason"])
        paired = [
            r
            for r in study["cases"]
            if r["suite"] in (*FRESH, "development") and r["selected"] is not None
        ]
        self.assertEqual(len(paired), 3)
        self.assertTrue(all(r["total_change"] == 0 for r in paired))
        self.assertEqual(
            get("outlook/study", {"cohort": "unseen"})["selection_reason"],
            study["selection_reason"],
        )

    def test_presentation_does_not_change_decision(self):
        results = get("outlook/study", {"cohort": "unseen", "against": "baseline"})
        self.assertEqual(len(results["cases"]), 4)
        before = deepcopy(results)
        for r in results["cases"]:
            r["quality"].clear()
        self.assertEqual(get("outlook/study", {"cohort": "unseen"}), before)
        for reference in METHODS:
            other = get("outlook/study", {"cohort": "unseen", "against": reference})
            for k in (
                "bounds",
                "method",
                "selection_reason",
                "revision",
                "commit",
                "availability_revision",
                "refresh",
            ):
                self.assertEqual(before[k], other[k])
            for a, b in zip(before["cases"], other["cases"], strict=True):
                for k in (
                    "quality",
                    "plan_id",
                    "selected",
                    "selected_subtotal",
                    "availability_revision",
                ):
                    self.assertEqual(a[k], b[k])
            for t in other["methods"]:
                self.assertIsNone(t["initial_max"])
                self.assertIsNone(t["fallback_max"])
                self.assertIsNone(t["recovery_max"])


if __name__ == "__main__":
    unittest.main()
