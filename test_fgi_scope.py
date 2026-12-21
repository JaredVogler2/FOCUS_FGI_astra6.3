from datetime import datetime, timezone
import unittest

from fgi_scope import Event, evaluate


def t(day, hour):
    return datetime(2030, 1, day, hour, tzinfo=timezone.utc)


class ScopeTest(unittest.TestCase):
    def test_gate_uses_local_calendar_and_carries_history(self):
        a = "DEMO"
        events = [
            Event(t(1, 13), 1, a, "scheduled_date", "2030-01-03"),
            Event(t(1, 13), 2, a, "open_job", "baseline"),
            Event(t(1, 13), 3, a, "open_job", "repair"),
            Event(t(1, 13), 4, a, "add_constraint", "old-hold"),
            Event(t(2, 13), 5, a, "complete_job", "baseline"),
            Event(t(2, 13), 6, a, "remove_constraint", "old-hold"),
            Event(t(2, 13), 7, a, "add_constraint", "current-hold"),
            Event(t(3, 14), 8, a, "complete_job", "repair"),
        ]
        (before,) = evaluate(reversed(events), t(3, 4), "America/New_York")
        self.assertEqual(before.status, "pre_gate")
        (entry,) = evaluate(events, t(3, 5), "America/New_York")
        self.assertEqual(
            (entry.status, entry.open_jobs, entry.active_constraints),
            ("in_scope", ("repair",), ("current-hold",)),
        )
        (after,) = evaluate(events, t(3, 14), "America/New_York")
        self.assertEqual(after.status, "no_open_work")

    def test_unknown_and_overdue_are_distinct(self):
        rows = evaluate(
            [
                Event(t(1, 10), 1, "A", "open_job", "repair"),
                Event(t(1, 10), 2, "B", "open_job", "repair"),
                Event(t(1, 10), 3, "B", "scheduled_date", "2030-01-01"),
            ],
            t(4, 10),
            "UTC",
        )
        self.assertEqual([r.status for r in rows], ["unknown_date", "in_scope"])

    def test_tied_order_fails_closed(self):
        row = Event(t(1, 10), 1, "A", "open_job", "repair")
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            evaluate([row, row], t(2, 10), "UTC")


if __name__ == "__main__":
    unittest.main()
