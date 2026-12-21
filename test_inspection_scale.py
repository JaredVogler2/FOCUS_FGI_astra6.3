"""Cross-check signed-off inspection measurements against both display receipts."""

import json
from pathlib import Path
import unittest

from audit_delivery import check
from workload import digest, encode

ROOT = Path(__file__).parent / "evidence"


class MeasuredInspectionTests(unittest.TestCase):
    def setUp(self):
        self.report = (ROOT / "inspection-scale.json").read_bytes()
        self.receipt = json.loads((ROOT / "inspection-delivery.json").read_bytes())

    def test_recorded_receipt(self):
        self.assertLessEqual(check(self.report, self.receipt), 900)

    def test_mutated_contract(self):
        for key, delta in (
            ("forecast_only", -1),
            ("released", 1),
            ("reserve_minutes", -60),
            ("open_actual", -1),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                data = json.loads(self.report)
                for row in data["rows"]:
                    if row["scene"] == "removal":
                        row["inspections"][key] += delta
                raw = encode(data)
                check(raw, self.receipt | {"report": digest(raw)})

    def test_mutated_board(self):
        for key, value in (("plan_id", "0" * 64), ("rows", 365), ("elapsed_s", 1)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                r = json.loads(json.dumps(self.receipt))
                r["phone"]["boards"][2][key] = value
                check(self.report, r)

    def test_mutated_calendar_and_penalty(self):
        for field in ("clock", "penalty", "time"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                data = json.loads(self.report)
                for row in data["rows"]:
                    if row["scene"] == "quiet":
                        if field == "clock":
                            row["shift"]["credit_date"] = "2031-01-01"
                        elif field == "penalty":
                            row["penalty"] = row["known_subtotal"]
                        else:
                            row["board_s"] = 901
                raw = encode(data)
                check(raw, self.receipt | {"report": digest(raw)})
