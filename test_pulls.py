"""Source evidence checks use independent manifests and no cache or solver."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from audit_pulls import census, reconcile
from workload import Calendar, capture, digest, encode

EVIDENCE = Path(__file__).parent / "evidence"


class PullAudit(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.src = self.home / "source"

    def test_exact_source_replay_against_browser_measurements(self):
        capture(self.src, 50000, Calendar.THREE_SHIFT)
        report = json.loads((EVIDENCE / "render-verified.json").read_bytes())
        cuts = reconcile(report, self.home)
        self.assertEqual(
            cuts, json.loads((EVIDENCE / "source-pulls.json").read_bytes())
        )
        self.assertEqual([r["changed"] for r in cuts], [30, 2, 29, 3, 3, 2, 1])
        self.assertEqual([r["reused"] for r in cuts], [0, 28, 0, 27, 27, 0, 0])
        self.assertEqual(
            [r["held"] for r in cuts], [0, 1666, 1666, 3317, 0, 1651, 1651]
        )
        self.assertTrue(cuts[-2]["fallback"])
        self.assertEqual(cuts[-1]["reusable"], 29)
        self.assertEqual(cuts[-1]["fetched"], 30)
        row = next(
            r for r in report["rows"] if r["scene"] == "quiet" and r["mode"] == "reuse"
        )
        for field, wrong in (
            ("fetched", 1),
            ("reused", 29),
            ("fallback", True),
            ("open", 49991),
        ):
            old = row[field]
            row[field] = wrong
            with self.assertRaisesRegex(ValueError, "mismatch"):
                reconcile(report, self.home)
            row[field] = old

    def test_later_visibility_on_unchanged_bytes(self):
        capture(self.src, 300, Calendar.THREE_SHIFT)
        time, shards = json.loads((self.src / "initial").read_bytes())
        rows, events = json.loads((self.src / shards["A29"]).read_bytes())
        events.append([time + 1, 800000, "add_constraint", "fixture hold"])
        packet = encode([rows, events])
        shards["A29"] = digest(packet)
        (self.src / digest(packet)).write_bytes(packet)
        for n, shift in enumerate((0, 1, 2)):
            (self.src / str(n)).write_bytes(encode([time + shift * 480, shards]))
        first, _ = census(self.src, "0", (None, {}))
        second, same_day = census(self.src, "1", first)
        self.assertEqual(
            (same_day["changed"], same_day["reusable"], same_day["held"]), (0, 29, 10)
        )
        _, new_day = census(self.src, "2", second)
        self.assertEqual(new_day["reusable"], 0)

    def test_bad_address_or_changed_payload(self):
        capture(self.src, 300, Calendar.THREE_SHIFT)
        time, shards = json.loads((self.src / "initial").read_bytes())
        (self.src / shards["A00"]).write_bytes(b"[]")
        with self.assertRaisesRegex(ValueError, "content mismatch"):
            census(self.src, "initial", (None, {}))
        shards["A00"] = "invalid"
        (self.src / "initial").write_bytes(encode([time, shards]))
        with self.assertRaisesRegex(ValueError, "address"):
            census(self.src, "initial", (None, {}))
