"""Synthetic handoff tests for the boundary between staging, scheduling and dispatch."""

from datetime import date
import sqlite3
import unittest

from migration.replay_slice import (
    AFTERNOON,
    MORNING,
    NIGHT,
    dispatch,
    prove,
    read,
    replay,
    seed,
)
from model import eligible
from verify import verify


class StagedCase(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        seed(self.db)

    def test_approved_rehearsal(self):
        checks = list(prove())
        self.assertEqual(len(checks), 3)
        self.assertIn(
            "2031-01-01 22:00 ET | credit 2031-01-02 shift 3 | eligible A", checks[0]
        )
        self.assertIn("dispatch none", checks[1])
        self.assertIn("dispatch B-01, B-02", checks[2])

    def test_replay_backwards_preserves_each_cut_and_original_penalty(self):
        for cut, price in (
            (AFTERNOON, 2235),
            (NIGHT, 30),
            (MORNING, 91515),
            (AFTERNOON, 2235),
        ):
            checked = replay(self.db, cut).checked
            c = checked.projection.physical
            b = next(r for r in c.rows if r.aircraft == "B")
            self.assertEqual(b.scheduled_date, date(2031, 1, 2))
            self.assertEqual(b.first_scheduled_date, date(2031, 1, 1))
            self.assertEqual(
                (b.status, b.active_constraints),
                ("pre_gate", ("review",)) if cut == NIGHT else ("in_scope", ()),
            )
            self.assertEqual(checked.forecast.total, price)
            self.assertTrue({"B-00", "C-01"} <= c.completed.keys())
            self.assertEqual(
                set(eligible(c)), {"A-01"} if cut == NIGHT else {"B-01", "B-02"}
            )
            self.assertNotIn("C-02", dispatch(checked))
            for booking in checked.forecast.work:
                self.assertTrue(all("external" not in name for name in booking.crew))
            verify(c, checked.firm)
            verify(checked.projection.expected, checked.forecast)

    def test_no_future_arrival_or_cross_line_join(self):
        morning = replay(self.db, MORNING).checked
        self.assertEqual(morning.conditional, {"B-01", "B-02"})
        self.assertEqual(morning.projection.parts[0].soi, "B-01")
        self.assertEqual(morning.projection.parts[0].line, "0002")
        self.assertEqual(morning.projection.parts[0].ecd, "2031-03-05")
        self.assertEqual(morning.projection.parts[0].used, MORNING + 21 * 1440)
        self.assertIsNone(morning.projection.parts[0].actual_arrival)
        self.assertIsNone(morning.firm.total)
        with self.assertRaisesRegex(ValueError, "parts"):
            verify(morning.projection.physical, morning.forecast)
        later = replay(self.db, AFTERNOON).checked
        self.assertEqual(later.conditional, set())
        self.assertTrue(later.projection.parts[0].actual_arrival)
        self.assertEqual(len(later.firm.work), 2)
        self.assertEqual(dispatch(morning), [])

    def test_missing_estimate_cannot_be_priced_as_free(self):
        self.db.execute("UPDATE part_payload SET ecd=NULL WHERE version=1")
        result = replay(self.db, MORNING)
        self.assertFalse(result.publishable)
        self.assertIsNone(result.checked.forecast.total)
        self.assertEqual(set(result.checked.forecast.blocked), {"B-01", "B-02"})

    def test_unseen_revision_cannot_backdate_a_release(self):
        self.db.execute(
            "UPDATE staged_events SET observed_at=? WHERE event_id='clear'",
            (AFTERNOON,),
        )
        hold = replay(self.db, MORNING)
        self.assertFalse(hold.publishable)
        self.assertIsNone(hold.checked.forecast.total)
        self.assertTrue(replay(self.db, AFTERNOON).publishable)

    def invalid(self, sql, why):
        with self.subTest(sql=sql):
            self.db.execute("SAVEPOINT defect")
            try:
                self.db.execute(sql)
                with self.assertRaisesRegex(ValueError, why):
                    replay(self.db, MORNING)
            finally:
                self.db.execute("ROLLBACK TO defect")
                self.db.execute("RELEASE defect")

    def test_staging_errors_stop_before_dispatch(self):
        for sql, why in (
            (
                "INSERT INTO staged_events SELECT * FROM staged_events WHERE event_id='clear'",
                "duplicate_version",
            ),
            (
                "UPDATE staged_events SET sequence_id=1 WHERE kind='open_job'",
                "ambiguous_order",
            ),
            (
                "UPDATE staged_events SET recorded_at=3.5 WHERE event_id='hold'",
                "invalid_revision",
            ),
            (
                "UPDATE staged_events SET source_id='' WHERE event_id='clear'",
                "invalid_revision",
            ),
            ("DELETE FROM part_payload WHERE version=1", "orphan_impact"),
            ("UPDATE part_payload SET line_number='2'", "orphan_impact"),
            ("UPDATE part_payload SET line_number='0001'", "owner mismatch"),
            (
                "UPDATE part_payload SET actual_arrival=999999999 WHERE version=1",
                "future_actual",
            ),
            (
                "INSERT INTO staged_jobs SELECT * FROM staged_jobs WHERE job_key='B-00'",
                "duplicate_job_keys",
            ),
            (
                "UPDATE staged_jobs SET line_number='0002' WHERE job_key='A-01'",
                "ambiguous_impact",
            ),
            ("UPDATE links SET parent='operation-of-C'", "Duplicate link"),
            (
                "UPDATE links SET parent='operation-of-C' WHERE child='A-01'",
                "Unknown link endpoint",
            ),
            ("DELETE FROM staged_events WHERE event_id='start-C-01'", "Missing start"),
            ("DELETE FROM staged_events WHERE event_id='end-C-01'", "In-progress SOIs"),
            (
                "DELETE FROM staged_events WHERE event_id='open-C-02'",
                "Staged job census",
            ),
            (
                "UPDATE staged_events SET entity_key='A' WHERE event_id='end-B-00'",
                "SOI identity",
            ),
            (
                "UPDATE staged_events SET kind='partial_operation' WHERE event_id='end-B-00'",
                "In-progress SOIs",
            ),
            (
                "UPDATE staged_events SET kind='partial_operation' WHERE event_id='unload'",
                "unsupported event kind",
            ),
        ):
            self.invalid(sql, why)

    def test_no_hidden_input_schema_inference(self):
        self.db.execute("ALTER TABLE staged_jobs RENAME COLUMN soi TO something_else")
        with self.assertRaises(sqlite3.OperationalError):
            read(self.db, MORNING)
