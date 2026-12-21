"""Boundary and revision checks for ECD-based forward scheduling."""

from datetime import datetime, timedelta
from unittest import TestCase
from zoneinfo import ZoneInfo

from etrac import Operation, minute, stamp
from forward_supply import (
    ArrivalPolicy,
    Release,
    arrivals,
    cap,
    estimate,
    local,
    releases,
)


ZONE = "America/New_York"
CUT = minute("2031-01-02T06:00-05:00")
INDEX = {"SOI1": Operation("0007", "SOI1"), "SOI2": Operation("0007", "SOI2")}


def part(observed, **kw):
    return (
        dict(
            etrac_id="impact1",
            part_number="SIM-FITTING",
            soi="SOI1",
            line_number="0007",
            ecd="2031-01-02T07:00-05:00",
            recorded_at=stamp(observed),
            effective_at=stamp(observed),
        )
        | kw
    )


def supply(*events, cutoff=CUT):
    return arrivals(events, INDEX, cutoff, ZONE)


class DateBounds(TestCase):
    def test_original_estimate_preserved_and_three_week_boundary_inclusive(self):
        end = CUT + 21 * 1440
        self.assertEqual(cap(CUT, ZONE), end)
        for offset in (-1, 0, 1, 14500):
            raw = stamp(end + offset)
            (row,) = supply(part(CUT, ecd=raw))
            self.assertEqual(row.ecd, raw)
            self.assertEqual(row.used, min(end, end + offset))
            self.assertEqual(row.capped, offset > 0)
            self.assertIsNone(row.actual_arrival)
            self.assertTrue(row.restricted)
        (row,) = supply(part(CUT, ecd="2031-02-15"))
        self.assertEqual(row.ecd, "2031-02-15")
        self.assertEqual(
            local(row.used, ZONE).isoformat(timespec="minutes"),
            "2031-01-23T06:00-05:00",
        )

    def test_spring_and_fall_follow_site_time_even_on_overnight(self):
        for month, hours in ((3, 503), (10, 505)):
            start = datetime(
                2031, month, 1 if month == 3 else 18, 22, tzinfo=ZoneInfo(ZONE)
            )
            cut = int(start.timestamp() // 60)
            bound = cap(cut, ZONE)
            self.assertEqual(local(bound, ZONE), start + timedelta(days=21))
            self.assertEqual((bound - cut) // 60, hours)
            self.assertEqual(
                estimate("2032-01-02", cut, ZONE, ArrivalPolicy()), (bound, True, False)
            )

    def test_date_only_does_not_invent_an_actual(self):
        (tomorrow,) = supply(part(CUT, ecd="2031-01-03"))
        self.assertEqual(tomorrow.used, minute("2031-01-03T00:00-05:00"))
        self.assertTrue(tomorrow.restricted)
        self.assertEqual(
            estimate("2031-01-02", CUT, ZONE, ArrivalPolicy()), (CUT, False, False)
        )
        self.assertEqual(
            estimate("2031-01-02", CUT, ZONE, ArrivalPolicy(date_minute=420)),
            (CUT + 60, False, False),
        )
        self.assertEqual(
            estimate("2031-01-01", CUT, ZONE, ArrivalPolicy()), (CUT, False, True)
        )
        self.assertEqual(
            estimate("2031-01-01", CUT, ZONE, ArrivalPolicy(overdue_minutes=None)),
            (None, False, True),
        )
        self.assertEqual(estimate("", CUT, ZONE, ArrivalPolicy()), (None, False, False))

    def test_unknown_time_ambiguous_time_and_invalid_policy(self):
        for ecd in ("2031-01-23T10:00", "2031-01-23T10:00:30+00:00", "2031-02-30"):
            with self.subTest(ecd=ecd), self.assertRaises(ValueError):
                supply(part(CUT, ecd=ecd))
        for clock in (-1, True, 1440):
            with self.assertRaises(ValueError):
                ArrivalPolicy(clock)
        with self.assertRaises(ValueError):
            estimate("2031-03-09", CUT, ZONE, ArrivalPolicy(date_minute=150))


class Revisions(TestCase):
    def test_latest_visible_ecd_actual_then_reopen_and_remove(self):
        data = [
            part(CUT - 90, ecd="2031-03-02"),
            part(CUT, effective_at=stamp(CUT - 80)),
            part(CUT + 10, actual_arrival=stamp(CUT + 5)),
            part(CUT + 12, status="reopened", ecd="2031-01-03"),
            part(CUT + 14, status="removed"),
        ]
        (original,) = supply(*data, cutoff=CUT - 1)
        self.assertTrue(original.capped)
        (revised,) = supply(*data[::-1])
        self.assertFalse(revised.capped)
        self.assertEqual(revised.used, CUT + 60)
        (at_hand,) = supply(*data, cutoff=CUT + 10)
        self.assertFalse(at_hand.restricted)
        self.assertEqual(at_hand.actual_arrival, stamp(CUT + 5))
        self.assertIsNone(at_hand.used)
        (again,) = supply(*data, cutoff=CUT + 12)
        self.assertTrue(again.restricted)
        self.assertIsNone(again.actual_arrival)
        (removed,) = supply(*data, cutoff=CUT + 14)
        self.assertFalse(removed.restricted)
        self.assertIsNone(removed.actual_arrival)
        self.assertEqual(revised.used, CUT + 60)

    def test_actual_date_alone_controls_the_single_soi(self):
        one = part(CUT, actual_arrival="2031-01-02")
        two = part(CUT, etrac_id="impact2", soi="SOI2")
        arrived, waiting = supply(one, two)
        self.assertFalse(arrived.restricted)
        self.assertTrue(waiting.restricted)
        for bad in (
            part(CUT, line_number="0099"),
            part(CUT, status="received"),
            part(CUT, actual_arrival=stamp(CUT + 1)),
            part(CUT - 5, actual_arrival=stamp(CUT - 2)),
        ):
            with self.assertRaises(ValueError):
                supply(bad)
        with self.assertRaises(ValueError):
            supply(two, two)
        with self.assertRaises(ValueError):
            supply(one, part(CUT - 1, soi="SOI2"))

    def test_hold_needs_its_own_visible_estimate(self):
        a = Release("A", "Review", CUT - 1, CUT + 1000)
        b = Release("A", "Review", CUT, None)
        hidden = Release("A", "Review", CUT + 2, CUT + 4)
        self.assertEqual(releases([hidden, b, a], CUT), (b,))
        self.assertEqual(releases([hidden, b, a], CUT - 1), (a,))
        with self.assertRaises(ValueError):
            releases([a, a], CUT)
