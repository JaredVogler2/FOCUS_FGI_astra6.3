from dataclasses import replace
from datetime import date, datetime
import unittest
from zoneinfo import ZoneInfo

from fgi_scope import Event, evaluate
from fleet_baseline import baseline
from fleet_cases import DUE, GOAL, reversal
from model import PenaltyClock, Rule, goal
from planner import outcomes
from shift_calendar import credit
from verify import verify


class ClockTests(unittest.TestCase):
    def test_revised_date_controls_admission_or_pricing_independently(self):
        t = datetime(2031, 1, 2, tzinfo=ZoneInfo("UTC"))
        rows = evaluate(
            [
                Event(t, 0, "A", "scheduled_date", "2030-12-30"),
                Event(t, 1, "A", "open_job", "A"),
                Event(t, 2, "A", "scheduled_date", "2031-01-02"),
                Event(t, 3, "B", "scheduled_date", "2031-01-01"),
                Event(t, 4, "B", "open_job", "B"),
            ],
            t,
            "UTC",
        )
        self.assertEqual(rows[0].first_scheduled_date, date(2030, 12, 30))
        self.assertEqual(rows[0].scheduled_date, date(2031, 1, 2))
        self.assertEqual(goal(rows[0], "UTC"), DUE - 2880)
        for policy, expected in [
            (PenaltyClock(), 2955),
            (PenaltyClock("current_744"), 0),
            (PenaltyClock("fixed", 0, 30, date(2031, 1, 2)), 45),
            (PenaltyClock("unconfirmed"), None),
            (PenaltyClock("fixed"), None),
        ]:
            c = replace(
                reversal(),
                rows=rows,
                rules={
                    "A": Rule(((0, 1),), "release", clock=policy),
                    "B": Rule(((0, 1),), "handoff", 15),
                },
            )
            finish, prices = outcomes(c, {"A": DUE + 75, "B": DUE + 150})
            self.assertEqual(prices, {"A": expected, "B": 165})
            self.assertEqual(finish["B"], DUE + 165)
            booked = baseline(c)
            self.assertTrue(verify(c, booked))
            self.assertEqual(booked.total is None, expected is None)
            if expected is None:
                forged = replace(booked, penalties={**booked.penalties, "A": 0})
                with self.assertRaisesRegex(ValueError, "economics"):
                    verify(c, forged)

    def test_eastern_overnight_never_opens_early(self):
        z = "America/New_York"
        night = datetime(2031, 1, 1, 22, tzinfo=ZoneInfo(z))
        day = datetime(2031, 1, 2, 6, tzinfo=ZoneInfo(z))
        early = datetime(2031, 1, 1, 12, tzinfo=ZoneInfo(z))
        events = [
            Event(early, i, "A", kind, value)
            for i, (kind, value) in enumerate(
                [
                    ("scheduled_date", "2031-01-02"),
                    ("actual_unload", "early"),
                    ("open_job", "prep"),
                    ("open_job", "A"),
                    ("complete_job", "prep"),
                    ("add_constraint", "withdrawn"),
                    ("remove_constraint", "withdrawn"),
                    ("add_constraint", "retained"),
                ]
            )
        ]
        self.assertEqual(
            credit(night, z), dict(shift_number=3, credit_date="2031-01-02")
        )
        (before,) = evaluate(events, night, z)
        (after,) = evaluate(events, day, z)
        self.assertEqual(before.status, "pre_gate")
        self.assertEqual(after.status, "in_scope")
        self.assertEqual(after.open_jobs, ("A",))
        self.assertEqual(after.active_constraints, ("retained",))

    def test_gap_and_fold_withhold_cost(self):
        c = reversal()
        z = "America/New_York"
        for day, m in [(date(2031, 3, 9), 150), (date(2031, 11, 2), 90)]:
            rule = Rule(((0, 2),), "release", clock=PenaltyClock("fixed", 0, m, day))
            self.assertIsNone(goal(c.rows[0], z, rule.clock))
            # Move site day far enough forward to retain physical eligibility.
            case = replace(
                c,
                zone=z,
                rows=tuple(replace(r, scheduled_date=GOAL) for r in c.rows),
                rules={**c.rules, "A": rule},
            )
            result = baseline(case)
            self.assertIsNone(result.penalties["A"])
            self.assertIsNotNone(result.finish["A"])
            verify(case, result)

    def test_clock_admission(self):
        c = reversal()
        for rule in [
            PenaltyClock("silent_reset"),
            PenaltyClock(minute_of_day=1440),
            PenaltyClock(day_offset=True),
            PenaltyClock(anchor=GOAL),
        ]:
            with self.assertRaisesRegex(ValueError, "clock"):
                baseline(replace(c, rules={"A": replace(c.rules["A"], clock=rule)}))
