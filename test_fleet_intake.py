"""Independent admission, source controls and calendar regression."""

from dataclasses import replace
from datetime import datetime
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zoneinfo import ZoneInfo

from fleet_intake import read, check_scope, expected
from fleet_source import CAL, ZONE, SCENES, capture, pins, IMPACT
from model import eligible, goal
from refresh import Store
from shift_calendar import credit


class IntakeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.root = Path(cls.tmp.name) / "source"
        cls.checksum = capture(cls.root, 9000, "development")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_calendar_carryover_cache_and_fallback(self):
        store = Store(CAL, zone=ZONE)
        path = Path(__file__).with_name("evidence") / "fleet-capacity-smoke.json"
        prior = json.loads(path.read_bytes())
        self.assertEqual(prior["source"], self.checksum)
        for i, scene in enumerate(SCENES):
            if i == 5:
                store.seals["A26"] = "stale"
            if i == 6:
                store = Store(CAL, zone=ZONE)
            data = read(self.root, store, scene, self.checksum)
            c = data.case
            report = data.report
            previous = [r["inputs"] for r in prior["rows"] if r["scene"] == scene]
            self.assertEqual(previous, [report] * 4)
            active = {r.aircraft for r in c.rows if r.status == "in_scope"}
            self.assertEqual(len(active), [28, 28, 30, 28, 30, 30, 29][i])
            self.assertEqual(active, expected(i))
            self.assertEqual(report["reused"], [0, 29, 0, 26, 25, 0, 0][i])
            self.assertEqual(report["fallback"], i == 5)
            self.assertEqual(
                report["forecast_only"], [540, 540, 528, 528, 510, 510, 510][i]
            )
            self.assertEqual(report["inspectors"], 3 if i in (2, 3, 5) else 12)
            self.assertTrue(all(b.key in eligible(c) for b in c.locks))
            self.assertEqual(c.locks, pins(9000, i))
            if i == 1:
                self.assertEqual(
                    credit(datetime.fromtimestamp(c.cutoff * 60, ZoneInfo(ZONE)), ZONE),
                    {"credit_date": "2031-01-02", "shift_number": 3},
                )
                self.assertNotIn("A28", active)
                self.assertEqual(c.slots[0].external, ((CAL.person(i, 0), "A28"),))
                self.assertIn("A28-0000", c.completed)
                self.assertEqual(c.jobs["A03-0181"].parents[-1].parent, "A28-0000")
            elif i == 2:
                self.assertEqual((report["baseline"], report["rework"]), (5400, 3600))
                self.assertNotIn("A28-0000", eligible(c))
                self.assertNotIn("A29-0000", eligible(c))
                self.assertEqual(c.rows[28].active_constraints, ())
                self.assertEqual(c.rows[29].active_constraints, ("open review",))
                self.assertFalse(c.receipts.issuperset(c.jobs[IMPACT].parts))
                self.assertEqual(report["special"], 1)
            elif i == 3:
                self.assertEqual(report["part_state"], "Past ECD")
                self.assertFalse(c.receipts.issuperset(c.jobs[IMPACT].parts))
                self.assertEqual(c.rows[2].status, "pre_gate")
                self.assertEqual(c.rows[23].status, "unknown_date")
                self.assertIsNone(goal(c.rows[26], ZONE, c.rules["A26"].clock))
            elif i == 4:
                self.assertTrue(c.receipts.issuperset(c.jobs[IMPACT].parts))
                self.assertNotEqual(
                    c.rows[2].first_scheduled_date, c.rows[2].scheduled_date
                )
                self.assertFalse(any(r.active_constraints for r in c.rows))
            elif i == 5:
                full = read(
                    self.root, Store(CAL, zone=ZONE), scene, self.checksum, "full"
                )
                self.assertEqual(full.report["normalized"], report["normalized"])
                self.assertEqual(full.case, c)
            elif i == 6:
                self.assertEqual(c.rows[27].status, "no_open_work")

    def test_mutating_expected_scope_cannot_pass(self):
        store = Store(CAL, zone=ZONE)
        c, _, _ = store.pull(self.root, "quiet", "full")
        truth = json.loads((self.root / "truth-quiet.json").read_bytes())
        for index, change in [
            (28, dict(status="in_scope")),
            (23, dict(open_jobs=())),
            (29, dict(active_constraints=())),
            (2, dict(first_scheduled_date=None)),
        ]:
            rows = list(c.rows)
            rows[index] = replace(rows[index], **change)
            with self.assertRaises(ValueError):
                check_scope(replace(c, rows=tuple(rows)), 1, truth)
        with self.assertRaisesRegex(ValueError, "prior completion"):
            check_scope(replace(c, completed={}), 1, truth)
        with self.assertRaisesRegex(ValueError, "source revision"):
            read(self.root, store, "quiet", "invalid")
        with self.assertRaisesRegex(ValueError, "calendar"):
            read(self.root, Store(CAL), "quiet", self.checksum)
