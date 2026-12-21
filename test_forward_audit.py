"""Regression tests use the complete twelve-path development pilot."""

from copy import deepcopy
import json
from pathlib import Path
import unittest

from forward_audit import audit, expect_parts, minute, stamp
from forward_decision import decision
from workload import digest, encode


class Pilot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).parent / "evidence" / "forward-pilot.json"
        cls.data = json.loads(path.read_bytes())

    def test_recomputed_economics_and_conditional_visibility(self):
        busy, late = audit(self.data)
        self.assertEqual(len(busy), 6)
        self.assertEqual(busy["baseline"]["penalty"], 2486927)
        self.assertEqual(busy["closeout"]["penalty"], 1985583)
        for x in busy.values():
            self.assertEqual(x["placed"], 9000)
            self.assertEqual(len(x["known_finished"]), 30)
            self.assertEqual(x["availability"]["conditional_sois"], 308)
        for x in late.values():
            self.assertEqual(len(x["known_finished"]), 28)
            self.assertEqual(len(x["known_priced"]), 27)
            self.assertIsNone(x["penalty"])
            self.assertIsNone(x["paired"]["economics"]["total_change"])
            self.assertEqual(x["availability"]["conditional_sois"], 608)
        with self.assertRaises(ValueError):
            decision([self.data])

    def test_false_estimate_rejected_even_when_all_local_fields_agree(self):
        for scene, idx, field, value in (
            ("busy", 1, "ecd", "2031-01-23"),
            ("busy", 1, "used", minute("2031-02-12T00:00-05:00")),
            ("busy", 1, "actual_arrival", "2031-01-02T10:30+00:00"),
            ("late", 0, "overdue", False),
            ("late", 1, "capped", True),
        ):
            with self.subTest(field=field):
                doc = deepcopy(self.data)
                for row in doc["rows"]:
                    if row["scene"] == scene:
                        r = row["availability"]
                        p = r["parts"][idx]
                        row["inputs"]["arrivals"][idx][field] = p[field] = value
                        if field == "used":
                            p["used_at"] = stamp(value)
                        row["availability_id"] = digest(encode(r))
                with self.assertRaisesRegex(ValueError, "Incorrect as-of"):
                    audit(doc)

    def test_no_early_or_imputed_arrival(self):
        for i in (0, 1):
            self.assertEqual(expect_parts(i, 0), [])
        for i in (4, 5, 6):
            actual = expect_parts(i, minute("2031-01-02T22:00-05:00"))
            self.assertTrue(
                all(x["actual_arrival"] and x["used"] is None for x in actual)
            )

    def test_cannot_omit_rows_move_the_clock_or_hide_partial_costs(self):
        for scene, field, value in (
            ("busy", "display_rows", 5),
            ("busy", "projected_in_window", 380),
            ("busy", "board_s", 906),
            ("late", "penalty", 0),
            ("late", "known_finished", ["A01"]),
            ("late", "known_priced", []),
            ("late", "attempts", []),
            ("late", "status", "LIMIT"),
        ):
            with self.subTest(field=field):
                doc = deepcopy(self.data)
                row = next(r for r in doc["rows"] if r["scene"] == scene)
                row[field] = value
                with self.assertRaises(ValueError):
                    audit(doc)

    def test_no_relabeling_blocked_or_conditional_as_completed(self):
        for field, value in (
            ("standby", ["A29-0141"]),
            ("conditional_sois", 0),
            ("holds", []),
            ("parts", []),
        ):
            with self.subTest(field=field):
                doc = deepcopy(self.data)
                row = doc["rows"][0]
                row["availability"][field] = value
                row["availability_id"] = digest(encode(row["availability"]))
                with self.assertRaises(ValueError):
                    audit(doc)
