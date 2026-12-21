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
        self.assertEqual(set(report["paths"]), {"baseline", "delay", "search"})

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
                doc["rows"][6]["paired"]["economics"]["total_change"] = 0
            if what == "incomplete":
                doc["rows"].pop()
            if what == "verify":
                third["trials"][1]["decision"] = "verification failed"
            if what == "selection":
                third["selected"] = "unchecked"
            with self.subTest(what=what), self.assertRaises(ValueError):
                audit(doc)

    def test_price_masks_are_identities(self):
        x = next(row for row in self.original["rows"] if row["scene"] == "late")
        y = deepcopy(x)
        y["known_priced"][0] = "A26"
        with self.assertRaisesRegex(ValueError, "matched"):
            change(x, y)
