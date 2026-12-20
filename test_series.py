"""Reproduce recorded statistics and exercise audit failures with permuted fixtures."""

import json
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_series import compare, published


class SeriesChecks(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).parent / "evidence" / "render-verified.json"
        report = json.loads(path.read_bytes())
        self.series = []
        for offset in range(3):
            trial = deepcopy(report)
            trial["order_offset"] = offset
            rows = trial["rows"]
            for n in range(0, len(rows), 3):
                rows[n : n + 3] = rows[n + offset : n + 3] + rows[n : n + offset]
            self.series.append(trial)

    def test_reproduce_three_measured_trials(self):
        evidence = Path(__file__).parent / "evidence"

        def read(name):
            return json.loads((evidence / f"render-{name}.json").read_bytes())

        result = compare([read(s) for s in ("verified", "1", "2")])
        self.assertEqual(result, read("series"))
        self.assertEqual(result["ordinary"]["n"], 45)
        self.assertEqual(result["in_cycle_fallback"]["n"], 6)
        self.assertLessEqual(result["ordinary"]["board_s"]["max"], 900)

    def test_archived_trials_and_cold_batches(self):
        folder = Path(__file__).parent / "evidence"
        expected = json.loads((folder / "all-displays.json").read_bytes())
        measured = published(folder)
        self.assertEqual(measured, expected)
        self.assertEqual((measured["trials"], measured["paths"]), (5, 105))
        self.assertEqual(measured["ordinary"]["n"], 75)
        self.assertEqual(measured["passed"], 75)
        self.assertEqual(measured["in_cycle_fallback"]["n"], 10)
        self.assertEqual(measured["initial"]["n"], 15)
        self.assertEqual(measured["recovery"]["n"], 15)
        self.assertEqual(len(measured["application_batches_s"]), 2)

    def test_duplicate_batch_does_not_inflate_sample_count(self):
        root = Path(__file__).parent / "evidence"
        with TemporaryDirectory() as tmp:
            copy = Path(tmp)
            for name in ("verified", "1", "2", "series"):
                p = root / f"render-{name}.json"
                (copy / p.name).write_bytes(p.read_bytes())
            for name in ("run", "delivery"):
                packet = (root / f"complete-{name}.json").read_bytes()
                for trial in ("complete", "dashboard"):
                    (copy / f"{trial}-{name}.json").write_bytes(packet)
            with self.assertRaisesRegex(ValueError, "Duplicate measured trial"):
                published(copy)

    def test_matched_positions_and_classes(self):
        r = compare(self.series)
        self.assertEqual(r["paths"], 63)
        self.assertEqual(r["ordinary"]["n"], 45)
        self.assertEqual(r["initial"]["n"], 9)
        self.assertEqual(r["recovery"]["n"], 9)
        self.assertEqual(r["in_cycle_fallback"]["n"], 6)
        for group in ("modes", "positions"):
            self.assertEqual([v["n"] for v in r[group].values()], [15] * 3)
        self.assertEqual(r["scenarios"]["busy"]["full"]["n"], 3)

    def test_repeated_offset_or_forged_order(self):
        with self.assertRaisesRegex(ValueError, "offset"):
            compare([self.series[0]] * 3)
        self.series[1]["rows"][:3] = self.series[0]["rows"][:3]
        with self.assertRaisesRegex(ValueError, "order"):
            compare(self.series)

    def test_matching_modes_within_one_trial_are_insufficient(self):
        for row in self.series[2]["rows"]:
            if row["scene"] == "late":
                row["board"] = "3" * 64
        with self.assertRaisesRegex(ValueError, "Divergent"):
            compare(self.series)
