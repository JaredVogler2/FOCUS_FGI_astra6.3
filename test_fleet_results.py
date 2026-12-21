"""The measured shift history can only grade adjacent visible cuts."""

from dataclasses import replace
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
import unittest
from unittest.mock import patch

from fleet_follow import opening
from fleet_release import get, replay
from fleet_results import pair, performance, reconcile
from fleet_source import SCENES
from shift_cycle import Completion, Cut, compare


class MeasuredGrades(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = replay()

    def report(self, **options):
        return get("economics/performance", dict(scene="recovery") | options)

    def test_closed_only_and_no_successor_lookahead(self):
        self.assertIsNone(self.report(scene="initial")["results"])
        original = opening
        reads = []

        def checked(data, key):
            reads.append(key)
            return original(data, key)

        pair.cache_clear()
        with patch("fleet_results.opening", checked):
            only_one = self.report(scene="quiet")
        self.assertEqual(reads, ["initial", "quiet"])
        self.assertEqual(only_one["closed_through"], "initial")
        trend = only_one["results"]["trend"]
        self.assertEqual(len(trend), 1)
        self.assertEqual(trend[0]["scene"], "initial")
        self.assertNotEqual(only_one["plan_id"], trend[0]["plan_id"])
        for scene in SCENES[1:]:
            details = self.report(scene=scene)["results"]
            closing = self.data.row(scene)["closure"]
            selected = [r for r in details["trend"] if r["selected"]]
            self.assertEqual(len(selected), 1)
            self.assertEqual(selected[0]["closed_at"], self.data.row(scene)["cutoff"])
            self.assertEqual(selected[0]["plan_id"], closing["plan_id"])
            self.assertEqual(details["score"], closing["score"])
            for k in ("unresolved", "earned", "planned"):
                self.assertEqual(details["summary"][k], closing[k])

    def test_credit_filter_and_partial_period(self):
        opts = dict(period="day", date="2031-01-02")
        overnight = self.report(**opts, duty="3")["results"]
        chosen = [r for r in overnight["trend"] if r["selected"]]
        self.assertEqual(len(chosen), 1)
        self.assertEqual(chosen[0]["scene"], "quiet")
        self.assertTrue(chosen[0]["cutoff"].startswith("2031-01-01T22:00"))
        self.assertEqual(chosen[0]["credit_date"], "2031-01-02")
        self.assertEqual(overnight["score"], self.data.row("busy")["closure"]["score"])
        visible = self.report(scene="busy", **opts)["results"]
        self.assertEqual(
            visible["coverage"], dict(expected=3, closed=1, complete=False)
        )
        self.assertIsNone(visible["score"])
        self.assertEqual(visible["summary"]["score"], overnight["score"])
        absent = self.report(period="day", date="2031-01-10")["results"]
        self.assertIsNone(absent["score"])
        self.assertIsNone(absent["summary"]["planned"])

    def test_each_shift_and_position_roll_up_the_same_frozen_minutes(self):
        filters = dict(period="range", start="2031-01-02", end="2031-01-03")
        data = self.report(**filters)
        report = data["results"]
        # The final 14:00 start has no next snapshot, so only five are closed.
        self.assertEqual(report["coverage"], dict(expected=6, closed=5, complete=False))
        self.assertIsNone(report["score"])
        nights = self.report(**filters, duty="3")["results"]
        self.assertEqual(nights["coverage"], dict(expected=2, closed=2, complete=True))
        self.assertEqual(nights["score"], nights["summary"]["score"])
        self.assertIsNotNone(nights["score"])
        # Independent reconstruction from the named bookings, counted once
        # per opening plan even when the same SOI is carried over.
        planned = completed = confirmed = 0
        for name, later in zip(SCENES[1:-1], SCENES[2:], strict=True):
            shift = opening(self.data, name)
            credited = {
                (c.aircraft, c.job)
                for c in opening(self.data, later).source.done
                if shift.source.at < c.finished <= shift.until
            }
            for task in shift.assignments:
                minutes = (task.end - task.start) * len(task.crew)
                planned += minutes
                if (task.aircraft, task.job) in credited:
                    completed += minutes
                    confirmed += 1
        score = (100 * Decimal(completed) / planned).quantize(
            Decimal("0.1"), rounding=ROUND_HALF_UP
        )
        self.assertEqual(report["summary"]["score"], float(score))
        self.assertEqual(report["summary"]["B"], planned)
        self.assertEqual(report["summary"]["P"], completed)
        self.assertEqual(report["summary"]["earned"], confirmed)
        for field, labels in data["units"].items():
            grouped = self.report(**filters, group=field)["results"]
            self.assertEqual(sorted(g["name"] for g in grouped["groups"]), labels)
            self.assertEqual(sum(g["B"] for g in grouped["groups"]), planned)
            for group in grouped["groups"]:
                specific = self.report(**filters, level=field, unit=group["name"])[
                    "results"
                ]
                self.assertEqual(specific["summary"] | {"name": group["name"]}, group)
        # Planning data does not acquire a fictitious organizational fact.
        self.assertTrue(
            all(
                a.mbu is None and a.superintendent is None
                for a in opening(self.data, "quiet").assignments
            )
        )

    def test_unresolved_missing_and_corrupted_evidence(self):
        before = opening(self.data, "busy")
        first = before.assignments[0]
        late = Cut(
            before.until,
            (),
            (Completion(first.job, "OTHER", before.until, before.until),),
        )
        receipt = compare(before, late)
        cutoff = self.data.row("busy")["cutoff"]
        teams, _ = reconcile(before, late, receipt, cutoff)
        self.assertEqual(receipt["unresolved"], len(before.assignments))
        self.assertTrue(all(t["score"] is None for t in teams))
        with self.assertRaises(ValueError):
            reconcile(before, late, receipt | {"score": 100}, cutoff)
        with self.assertRaises(ValueError):
            reconcile(before, late, receipt, self.data.row("quiet")["cutoff"])
        with self.assertRaises(ValueError):
            reconcile(before, replace(late, at=late.at + 1), receipt, cutoff)
        self.assertTrue(datetime.fromisoformat(cutoff).utcoffset())

    def test_reject_mixed_windows_and_unknown_filters(self):
        for bad in (
            dict(opening="recovery"),
            dict(scene="busy", opening="late"),
            dict(period="range", start="2031-01-03", end="2031-01-02"),
            dict(period="range", start="2031-01-01"),
            dict(period="day", opening="initial"),
            dict(period="day", duty="4"),
            dict(period="day", date="20310102"),
            dict(level="team", unit="Other"),
            dict(level="superintendent", unit=""),
            dict(group="person"),
            dict(shift="2"),
            dict(date=None),
            dict(duty="3"),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                performance(self.data, **(dict(scene="recovery") | bad))
