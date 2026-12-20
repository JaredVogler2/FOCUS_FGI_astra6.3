"""Third shift is credited to the day after its local 22:00 opening, including weekends."""

import unittest
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from fgi_scope import Event, evaluate
from shift_calendar import credit, window


class CreditTests(unittest.TestCase):
    def test_sunday_wednesday_and_boundaries(self):
        for start, expected in (
            ("2026-12-20", "2026-12-21"),
            ("2026-12-23", "2026-12-24"),
            ("2026-12-31", "2027-01-01"),
            ("2028-02-29", "2028-03-01"),
        ):
            zone = "America/Los_Angeles"

            def t(day, clock):
                return (
                    datetime.fromisoformat(day + "T" + clock)
                    .replace(tzinfo=ZoneInfo(zone))
                    .astimezone(timezone.utc)
                )

            origin = t(start, "22:00")
            for moment in (
                origin,
                t(start, "23:59"),
                t(expected, "00:00"),
                t(expected, "05:59"),
            ):
                self.assertEqual(
                    credit(moment, zone), dict(shift_number=3, credit_date=expected)
                )
            self.assertEqual(
                credit(t(start, "21:59"), zone), dict(shift_number=2, credit_date=start)
            )
            self.assertEqual(
                credit(t(expected, "06:00"), zone),
                dict(shift_number=1, credit_date=expected),
            )
            self.assertEqual(credit(t(expected, "14:00"), zone)["shift_number"], 2)
            first, last = window(date.fromisoformat(expected), 3, zone)
            self.assertEqual((first, last), (origin, t(expected, "06:00")))
            events = [
                Event(origin, 1, "A", "open_job", "J"),
                Event(origin, 2, "A", "scheduled_date", expected),
            ]
            self.assertEqual(evaluate(events, origin, zone)[0].status, "pre_gate")
            self.assertEqual(evaluate(events, last, zone)[0].status, "in_scope")

    def test_dst_changes_elapsed_time_only(self):
        for day, span in ((date(2026, 3, 8), 7), (date(2026, 11, 1), 9)):
            zone = "America/New_York"
            opening, closing = window(day, 3, zone)
            self.assertEqual((closing.timestamp() - opening.timestamp()) / 3600, span)
            self.assertEqual(credit(opening, zone)["credit_date"], day.isoformat())
        with self.assertRaises(ValueError):
            credit(datetime(2026, 12, 20, 22), "UTC")
        with self.assertRaises(ValueError):
            window(date(2026, 1, 1), 4, "UTC")
