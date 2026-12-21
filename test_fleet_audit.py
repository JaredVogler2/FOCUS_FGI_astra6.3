"""Negative tests preserve the original clocks, coverage and publication gates."""

from copy import deepcopy
import json
from pathlib import Path
import unittest

from audit_fleet import audit
from fleet_decision import change


class AcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).parent / "evidence" / "fleet-development.json"
        cls.original = json.loads(path.read_bytes())

    def test_receipt(self):
        report = audit(self.original)
        self.assertEqual(report["jobs"], 50000)
        self.assertEqual(
            set(report["paths"]),
            {"baseline", "delay", "search", "capacity", "closeout", "restart"},
        )

    def test_false_economics(self):
        for field, datum in (
            ("penalty", 0),
            ("subtotal", 12),
            ("known_priced", []),
            ("blocked_keys", "0" * 64),
        ):
            doc = deepcopy(self.original)
            row = next(
                x
                for x in doc["rows"]
                if x["scene"] == "busy" and x["method"] == "search"
            )
            row[field] = datum
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit(doc)

    def test_mutated_clock_fallback_and_crew(self):
        changes = [
            ("board_s", 901),
            ("forecast_s", 1),
            ("fallback_verified", None),
            ("verified", False),
            ("display_rows", 1),
            ("preferences_preserved", False),
            ("protected", 0),
            ("incumbent_s", float("inf")),
            ("training_witnesses", 0),
        ]
        for field, value in changes:
            doc = deepcopy(self.original)
            row = next(
                x
                for x in doc["rows"]
                if x["scene"] == "fallback" and x["method"] == "search"
            )
            row[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit(doc)

    def test_missing_trial_timing_and_coverage(self):
        for what in (
            "coverage",
            "charge",
            "reordered",
            "elapsed",
            "partial",
            "incomplete",
            "verify",
            "selection",
        ):
            doc = deepcopy(self.original)
            first, second, third = doc["rows"][:3]
            if what == "coverage":
                third["inputs"]["scope"]["A29"] = "in_scope"
            if what == "charge":
                second["prices"]["A00"] += 10
            if what == "reordered":
                doc["rows"][:2] = [second, first]
            if what == "elapsed":
                third["trials"][0]["seconds"] = 901
            if what == "partial":
                next(
                    r
                    for r in doc["rows"]
                    if r["scene"] == "busy" and r["method"] == "search"
                )["paired"]["economics"]["total_change"] = 0
            if what == "incomplete":
                doc["rows"].pop()
            if what == "verify":
                third["trials"][1]["decision"] = "verification failed"
            if what == "selection":
                third["selected"] = "unchecked"
            with self.subTest(what=what), self.assertRaises(ValueError):
                audit(doc)

    def test_capacity_cannot_promote_a_surrogate_or_skip_control(self):
        for mutation in (
            "bound",
            "unproved",
            "offset",
            "mask",
            "earlier",
            "order",
            "skip",
            "duplicate",
            "budget",
        ):
            doc = deepcopy(self.original)
            row = next(
                r
                for r in doc["rows"]
                if r["method"] == "capacity" and r["scene"] == "busy"
            )
            ranks = [t["details"] for t in row["trials"] if t["decision"] == "ranking"]
            if mutation == "bound":
                ranks[1]["covered_bound"] = ranks[1]["objective"]
            if mutation == "unproved":
                ranks[0]["model_status"] = "LIMIT"
            if mutation == "offset":
                ranks[0]["offset"] = 2
            if mutation == "mask":
                ranks[0]["covered_names"] = row["known_priced"][:-1]
            if mutation == "earlier":
                row["trials"][2]["details"]["order"].reverse()
            if mutation == "order":
                ranks[0]["order"].reverse()
            if mutation == "skip":
                row["trials"].pop()
            if mutation == "duplicate":
                row["trials"].append(row["trials"][-3])
            if mutation == "budget":
                ranks[0]["subset_states"] = 30001
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                audit(doc)

    def test_restricted_proposals_need_reconciled_receipts(self):
        for field in (
            "improvement",
            "seconds",
            "changed",
            "nodes",
            "lo",
            "status",
            "partial",
            "order",
            "missing",
            "moves",
            "control",
        ):
            doc = deepcopy(self.original)
            row = next(
                r
                for r in doc["rows"]
                if r["method"] == "closeout" and r["scene"] == "busy"
            )
            trial = row["trials"][-1]
            step = trial["details"]["slices"][-1]
            if field in ("improvement", "changed"):
                step[field] += 1
            elif field in ("seconds", "nodes"):
                step[field] = 100000
            elif field == "lo":
                step["lo"] = 0
            elif field == "status":
                step["status"] = "OPTIMAL"
            elif field == "partial":
                trial["delta"]["total_change"] = trial["delta"]["covered_change"]
            elif field == "order":
                row["trials"][-1], row["trials"][-2] = row["trials"][-2], trial
            elif field == "moves":
                trial["details"]["moved"] += 1
            elif field == "missing":
                row["trials"].pop()
            elif field == "control":
                doc["rows"][0]["trials"].append(trial)
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit(doc)

    def test_price_masks_are_identities(self):
        x = next(row for row in self.original["rows"] if row["scene"] == "late")
        y = deepcopy(x)
        y["known_priced"][0] = "A26"
        with self.assertRaisesRegex(ValueError, "matched"):
            change(x, y)
