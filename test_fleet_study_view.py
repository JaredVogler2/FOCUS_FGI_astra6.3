"""The decision stays fixed when switching workloads or comparison methods."""

from copy import deepcopy
import json
from statistics import mean
import unittest

from fleet_release import get
from fleet_study_view import ROOT, COHORTS, METHODS, FRESH, SUITES, compare


class StudyPairs(unittest.TestCase):
    def setUp(self):
        self.docs = [
            json.loads((ROOT / f"fleet-{k}.json").read_bytes())
            for k in ("development", "heldout")
        ]

    def test_increases_and_decreases_tie_to_actual_tariff(self):
        d = compare(self.docs, "capacity", "all", "search")
        self.assertEqual(len(d["cases"]), 14)
        for item in d["cases"]:
            if item["scene"] in ("late", "busy"):
                self.assertIsNone(item["selected"])
                self.assertIsNone(item["total_change"])
                self.assertEqual(
                    item["partial_change"], item["increases"] + item["decreases"]
                )
            else:
                self.assertIsNone(item["partial_change"])
                self.assertEqual(
                    item["total_change"], item["increases"] + item["decreases"]
                )
            self.assertEqual(
                item["priced"]
                + len(item["unknown_finish"])
                + len(item["unknown_price"]),
                item["eligible"],
            )
            self.assertEqual(item["protected"], 8)
        other = compare(self.docs, "capacity", "heldout", "baseline")
        self.assertEqual(len(other["cases"]), 7)
        for method in other["methods"]:
            self.assertEqual(method["ordinary"], 5)
            self.assertEqual(method["passed"], 5)
            self.assertEqual(method["full"]["cases"], 5)
            self.assertEqual(method["partial"]["cases"], 2)

    def test_extreme_aircraft_and_remainder_use_only_paired_prices(self):
        d = compare(self.docs, "capacity", "all", "baseline")
        seen = 0
        for item in d["cases"]:
            proof = item["contributors"]
            data = next(s for s in self.docs if s["suite"] == item["suite"])
            rows = {r["method"]: r for r in data["rows"] if r["scene"] == item["scene"]}
            old, new = rows["baseline"], rows["capacity"]
            costs = {
                a: new["prices"][a] - old["prices"][a] for a in new["known_priced"]
            }
            picks = proof["largest"]
            self.assertEqual(proof["other_priced"] + len(picks), item["priced"])
            self.assertEqual(
                [p["change"] for p in picks],
                [v for v in (max(0, *costs.values()), min(0, *costs.values())) if v],
            )
            seen += len(picks) == 2
            for entry in picks:
                a = entry["aircraft"]
                self.assertEqual(entry["after"] - entry["before"], costs.pop(a))
                self.assertEqual(
                    entry["minutes"], new["finishes"][a] - old["finishes"][a]
                )
                self.assertGreater(entry["minutes"] * entry["change"], 0)
            self.assertEqual(proof["other_change"], sum(costs.values()))
            self.assertEqual(
                proof["other_change"] + sum(p["change"] for p in picks),
                item["selected_subtotal"] - item["reference_subtotal"],
            )
        self.assertGreater(seen, 0)
        for item in compare(self.docs, "capacity", "all", "capacity")["cases"]:
            self.assertEqual(
                item["contributors"],
                dict(largest=[], other_priced=item["priced"], other_change=0),
            )

    def test_incomparable_receipts_cannot_be_displayed_as_savings(self):
        for field in ("known_finished", "known_priced", "prices"):
            data = deepcopy(self.docs)
            r = next(r for r in data[0]["rows"] if r["method"] == "capacity")
            if field == "prices":
                r[field]["A01"] += 1
            else:
                r[field].pop()
            with self.subTest(field=field), self.assertRaises(ValueError):
                compare(data, "capacity", "development", "baseline")

    def test_bad_parameters_do_not_switch_snapshots(self):
        for params in (
            dict(scene="busy"),
            dict(cohort="all", against="missing"),
            dict(cohort="invented"),
        ):
            with self.assertRaises(ValueError):
                get("economics/study", params)


class PublishedStudy(unittest.TestCase):
    def test_bounds_are_fixed_against_the_control_and_isolated_from_views(self):
        original = get("economics/study", {"against": "baseline"})
        change = get("economics/study", {"against": original["method"]})
        self.assertEqual(original["bounds"], change["bounds"])
        for before, after in zip(original["cases"], change["cases"], strict=True):
            self.assertEqual(before["quality"], after["quality"])
            q = before["quality"]
            self.assertEqual(q["lower"] + q["remaining"], before["selected_subtotal"])
            self.assertEqual(q["full"], before["selected"] is not None)
            self.assertEqual(q["baseline_total"], before["reference"])
            if q["full"]:
                self.assertEqual(q["reduction"], -before["total_change"])
                self.assertEqual(after["total_change"], 0)
            else:
                self.assertIsNone(q["reduction"])
                self.assertIsNone(q["captured_bp"])
                self.assertIsNone(after["total_change"])
                self.assertEqual(after["partial_change"], 0)
            q.clear()
        self.assertEqual(
            change, get("economics/study", {"against": original["method"]})
        )

    def test_cohorts_clocks_and_forecast_coverage(self):
        initial = get("economics", {})
        for cohort in COHORTS:
            d = get("economics/study", dict(cohort=cohort, against="search"))
            n = (
                len(FRESH)
                if cohort == "unseen"
                else len(SUITES)
                if cohort == "all"
                else 1
            )
            self.assertEqual(d["method"], initial["method"])
            self.assertEqual([r["method"] for r in d["methods"]], list(METHODS))
            chosen = next(r for r in d["methods"] if r["method"] == d["method"])
            self.assertEqual(
                chosen["mean"],
                round(
                    mean(
                        x["selected"] for x in d["cases"] if x["selected"] is not None
                    ),
                    2,
                ),
            )
            self.assertEqual(chosen["full"]["cases"], n * 5)
            self.assertEqual(chosen["partial"]["cases"], n * 2)
            self.assertEqual(chosen["verified"], n * 7)
            self.assertEqual(
                chosen["board_max"],
                max(x["board_s"] for x in d["cases"] if x["ordinary"]),
            )
            self.assertEqual(
                chosen["forecast_max"],
                max(x["forecast_s"] for x in d["cases"] if x["ordinary"]),
            )
            self.assertEqual(
                chosen["fallback_max"],
                max(x["board_s"] for x in d["cases"] if x["fallback"]),
            )
            self.assertEqual(len(d["refresh"]), 3)
            self.assertEqual(sum(x["fallbacks"] for x in d["refresh"]), 2)
            self.assertEqual(d["refresh_suite"], "heldout")
            self.assertEqual(len(d["cases"]), 7 * n)
            limits = [t["quality"] for t in d["cases"] if t["selected"] is not None]
            stats = d["bounds"]
            self.assertEqual(stats["full"], 5 * n)
            self.assertEqual(stats["partial"], 2 * n)
            self.assertEqual(
                stats["max_remaining"], max(q["remaining"] for q in limits)
            )
            self.assertEqual(stats["worst_bp"], max(q["upper_bp"] for q in limits))
            captures = [
                q["captured_bp"] for q in limits if q["captured_bp"] is not None
            ]
            self.assertEqual(stats["minimum_captured_bp"], min(captures))
            self.assertEqual(stats["ratios"], len(captures))
            if cohort == "unseen":
                self.assertEqual({x["suite"] for x in d["cases"]}, set(FRESH))
            d["methods"][0].clear()
        self.assertEqual(initial, get("economics", {}))
        self.assertEqual(get("economics/study", {})["methods"][0]["method"], "baseline")
