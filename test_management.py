"""Shift-level authorization boundaries for the synthetic management projections."""

import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import workforce
from demo_shifts import bundle
from experience import verify_schedule_priority
from management import aggregate
from planner import solve
from workspace import App


class ManagementTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.app = App(Path(tmp.name) / "management.db")

    def read(self, name, **query):
        return self.app.read("/api/v1/" + name, query)

    def test_pool_closed_shifts_by_credit_date(self):
        day = dict(period="day", date="2031-03-18")
        self.assertIsNone(
            self.read("rollup", period="day", date="2031-03-19")["summary"]["score"]
        )
        self.assertEqual(self.read("rollup", **day)["summary"]["score"], 89.3)
        evening = self.read("rollup", shift="second", **day, duty="1")
        self.assertEqual(evening["summary"]["score"], 86)
        report = self.read("rollup", shift="following", **day)
        self.assertEqual(
            [
                report["summary"][k]
                for k in ("count", "planned", "earned", "B", "P", "score")
            ],
            [3, 125, 109, 10845, 9405, 86.7],
        )
        self.assertEqual(
            self.read("rollup", shift="following", duty="2", **day)["summary"][
                "earned"
            ],
            39,
        )
        r = self.read(
            "rollup",
            period="range",
            start="2031-03-17",
            end="2031-03-18",
            shift="following",
        )
        self.assertEqual(r["summary"]["count"], 6)
        self.assertEqual(sum(g["P"] for g in r["groups"]), r["summary"]["P"])
        self.assertIsNone(aggregate([])["score"])
        self.assertIsNone(
            aggregate([self.app.data["history"][0] | dict(P=None)])["gap"]
        )

    def test_organization_and_position(self):
        q = dict(shift="following", period="day", date="2031-03-18")
        assembly = self.read(
            "rollup", level="mbu", unit="Assembly", group="superintendent", **q
        )
        self.assertEqual(
            {g["name"] for g in assembly["groups"]}, {"Position A", "Position B"}
        )
        position = self.read("rollup", level="superintendent", unit="Position C", **q)
        self.assertEqual(
            {g["name"] for g in position["groups"]}, {"Interiors", "Quality"}
        )
        self.assertEqual(assembly["summary"]["P"] + position["summary"]["P"], 9405)
        team = self.read("rollup", level="team", unit="Systems", shift="second")
        self.assertEqual(team["summary"]["score"], 80)
        close = self.read("closure", level="team", unit="Systems", shift="second")
        self.assertEqual(close["score"], 80)
        self.assertEqual(close["planned"], team["summary"]["planned"])
        self.assertTrue(all(r["team"] == "Systems" for r in close["outcomes"]))
        rows = self.read("priorities", level="superintendent", unit="Position C")[
            "items"
        ]
        self.assertTrue(
            rows and all(r["team"] in ("Interiors", "Quality") for r in rows)
        )
        self.assertEqual([r["rank"] for r in rows], sorted(r["rank"] for r in rows))
        self.assertNotIn("Forecast", [r["status"] for r in rows])

    def test_sunday_and_wednesday_rollups_use_following_credit_day(self):
        for night, day, jobs, score in (
            ("2031-03-16", "2031-03-17", 21, 75.0),
            ("2031-03-12", "2031-03-13", 22, 78.6),
        ):
            q = dict(period="day", date=day, duty="3")
            r = self.read("rollup", **q)
            self.assertEqual(
                (r["summary"]["earned"], r["summary"]["score"]), (jobs, score)
            )
            self.assertEqual(r["coverage"], dict(closed=1, expected=1, complete=True))
            (row,) = [x for x in r["trend"] if x["selected"]]
            self.assertEqual(row["at"], night + "T22:00+00:00")
            close = self.read("closure", plan_id=row["plan_id"])
            self.assertEqual((close["credit_date"], close["shift_number"]), (day, 3))
            self.assertEqual(close["earned"], jobs)
            previous = self.read("rollup", period="day", date=night)
            self.assertNotIn(
                row["plan_id"],
                [x["plan_id"] for x in previous["trend"] if x["selected"]],
            )
            for group in ("team", "superintendent", "mbu"):
                grouped = self.read("rollup", group=group, **q)
                self.assertEqual(sum(g["earned"] for g in grouped["groups"]), jobs)

    def test_bad_query(self):
        for q in (
            dict(level="team", unit="Missing"),
            dict(level="superintendent", unit="Assembly"),
            dict(level="person"),
            dict(period="range", start="2031-03-18"),
            dict(period="range", start="2031-03-18", end="2031-03-17"),
            dict(period="day", date="2031-02-31"),
            dict(period="other"),
            dict(plan_id="invalid"),
            dict(group="person"),
            dict(duty="other"),
        ):
            with self.assertRaises(ValueError):
                self.read("rollup", **q)
        with self.assertRaises(ValueError):
            self.read("labor", soi="WO-4100", bemsid="unknown")

    def test_mechanic_directory_and_clocks(self):
        records = self.read("mechanics")["items"]
        self.assertEqual(len({r["bemsid"] for r in records}), len(records))
        for j in self.read("dispatch")["items"]:
            for name, b in zip(j["crew"], j["bemsids"], strict=True):
                (m,) = self.read("mechanics", bemsid=b)["items"]
                self.assertEqual((m["name"], m["team"]), (name, j["team"]))
                self.assertIn(j["soi"], m["assignments"])
                self.assertTrue(
                    all(
                        any(q["name"] in alternatives for q in m["qualifications"])
                        for alternatives in j["qualifications"]
                    )
                )
        q = dict(soi="WO-4120", bemsid="SIM-M004")
        r = self.read("labor", **q)
        self.assertEqual(r["touches"], 6)
        self.assertEqual(len({x["transaction_id"] for x in r["items"]}), 6)
        self.assertEqual(self.read("mechanics", **q)["items"][0]["soi_touches"], 6)
        self.assertEqual(
            self.read("dispatch", **q)["items"][0]["choice"]["touches"], [6]
        )
        self.assertIsNone(
            self.read("mechanics", soi="unknown")["items"][0]["soi_touches"]
        )
        q = dict(soi="WO-4141", bemsid="SIM-M008")
        self.assertEqual(self.read("labor", **q)["touches"], 3)
        self.assertEqual(self.read("labor", shift="night", **q)["touches"], 4)

    def test_off_shift_history_cannot_cover_a_critical_job(self):
        schedules = []
        for name, number in (("day", 1), ("second", 2), ("night", 3), ("following", 1)):
            people = self.read("mechanics", shift=name)["items"]
            active = {r["bemsid"] for r in people if r["on_shift"]}
            self.assertEqual(len(people), 72)
            self.assertEqual(len(active), 24)
            self.assertEqual(
                active, {r["bemsid"] for r in people if r["shift_numbers"] == [number]}
            )
            schedules.append(active)
            self.assertTrue(
                all(
                    set(a["bemsids"]) <= active
                    for a in self.read("baseline", shift=name)["assignments"]
                )
            )
        self.assertEqual(len(set.union(*schedules)), 72)
        self.assertEqual(schedules[0], schedules[-1])
        (off,) = self.read("mechanics", bemsid="SIM-M028", soi="WO-4120")["items"]
        self.assertEqual((off["soi_touches"], off["on_shift"]), (9, False))
        self.assertFalse(off["assignments"])
        (selected,) = self.read("dispatch", soi="WO-4120")["items"]
        self.assertEqual(
            (selected["bemsids"], selected["choice"]["touches"]), (["SIM-M004"], [6])
        )

    def test_preserve_clock_evidence(self):
        # Subsequent requests are served from this cutoff's captured labor facts.
        q = dict(soi="WO-4120", bemsid="SIM-M004")
        with patch(
            "workforce.clocks", side_effect=AssertionError("labor feed reopened")
        ):
            r = self.read("labor", **q)
        self.assertEqual(r["labor_revision"], self.read("baseline")["labor_revision"])
        self.assertEqual((r["touches"], len(r["labor_revision"])), (6, 64))
        clocks = list(workforce.clocks())
        # Correction to a prior entry with the same touch count must still be detectable.
        clocks[0] = replace(clocks[0], start=clocks[0].start - 1)
        with self.assertRaisesRegex(ValueError, "frozen plan conflict"):
            App(self.app.path, clocks=clocks)
        self.assertEqual(self.read("labor", **q), r)

    def test_control_comparison_for_all_four_snapshots(self):
        for shift in ("day", "second", "night", "following"):
            c, _, _, p, captures = bundle(shift)
            control = solve(c)
            verify_schedule_priority(c, control, p)
            self.assertEqual(
                {a.job for a in captures[-1].assignments}, set(p.crew_choices)
            )
            self.assertEqual(set(c.locks) - set(p.work), set())
            for a in captures[-1].assignments:
                self.assertEqual(
                    a.bemsids, tuple(c.slots[0].roster[x].bemsid for x in a.crew)
                )
            if shift == "day":
                self.assertEqual(sum(r["changed"] for r in p.crew_choices.values()), 6)
                self.assertEqual(p.crew_choices["WO-4120"]["touches"], [6])
                row = p.crew_choices["WO-4126"]
                self.assertEqual(
                    (row["slack_minutes"], row["mode"], row["touches"], row["changed"]),
                    (75, "Critical", [3], False),
                )
                self.assertEqual(p.crew_choices["WO-4182"]["touches"], [0])

    def test_prior_twelve_hour_calendar_control(self):
        # Preserve the prior 315-minute margin and eight-change gate on the original slot grid.
        c = bundle("day")[0]
        slots = tuple(
            replace(s, start=s.start + 240 * s.shift, end=s.end + 240 * s.shift)
            for s in c.slots
        )
        c = replace(c, slots=slots)
        p = solve(c, experience=workforce.history(c))
        verify_schedule_priority(c, solve(c), p)
        self.assertEqual(sum(r["changed"] for r in p.crew_choices.values()), 8)
        self.assertEqual(p.crew_choices["WO-4120"]["touches"], [6])
        self.assertEqual(p.crew_choices["WO-4126"]["slack_minutes"], 315)
        self.assertEqual(p.crew_choices["WO-4126"]["touches"], [0])

    def test_credit_and_partial_days_over_rest(self):
        for at, date in (
            ("2026-12-20T22:00:00Z", "2026-12-21"),
            ("2026-12-23T22:00:00Z", "2026-12-24"),
            ("2026-12-23T14:00:00-08:00", "2026-12-24"),
        ):
            identity = self.read("calendar", at=at)
            self.assertEqual(
                (identity["credit_date"], identity["shift_number"]), (date, 3)
            )
            self.assertEqual(identity["end"], date + "T06:00+00:00")
            self.assertEqual(identity["elapsed_minutes"], 480)
        for at in ("2026-12-20T22:00", " ", "2026-12-21", "9999-12-31T22:00Z"):
            with self.assertRaises(ValueError):
                self.read("calendar", at=at)
        for shift, count in (("day", 1), ("second", 2), ("night", 3), ("following", 3)):
            result = self.read("rollup", period="day", shift=shift, date="2031-03-18")
            self.assertEqual(
                result["coverage"], dict(closed=count, expected=3, complete=count == 3)
            )
        for api in ("tracker", "baseline", "priorities"):
            x = self.read(api, shift="night")
            self.assertEqual((x["credit_date"], x["shift_number"]), ("2031-03-19", 3))

    def test_asof_priorities_and_scoped_tracker(self):
        criteria = dict(level="superintendent", unit="Position A")
        roster = self.read("mechanics", duty="on", **criteria)["items"]
        self.assertEqual(len(roster), 6)
        self.assertTrue(all(m["on_shift"] for m in roster))
        active = self.read("tracker", elapsed=360, **criteria)
        self.assertEqual({t["team"] for t in active["teams"]}, {"Structures"})
        self.assertEqual(active["summary"]["planned"], len(active["rows"]))
        self.assertEqual(
            active["summary"]["confirmed"],
            sum(r["state"] == "Confirmed" for r in active["rows"]),
        )
        self.assertTrue(
            all(r["superintendent"] == "Position A" for r in active["rows"])
        )
        items = self.read("priorities", view="attention", elapsed=360, **criteria)
        self.assertEqual(items["plan_id"], active["plan_id"])
        self.assertTrue(items["provisional"])
        self.assertEqual(
            {j["id"] for j in items["items"]},
            {r["soi"] for r in active["rows"] if r["state"] in ("Blocked", "Overdue")},
        )
        self.assertIn("WO-4186", {j["soi"] for j in items["items"]})
        self.assertTrue(
            all(
                r["observation"]["state"] in ("Blocked", "Overdue")
                for r in items["items"]
            )
        )
        for api, q in (
            ("tracker", dict(level="bad")),
            ("priorities", dict(view="attention")),
            ("priorities", dict(elapsed=480)),
            ("mechanics", dict(duty="bad")),
        ):
            with self.assertRaises(ValueError):
                self.read(api, **q)

    def test_explain_without_promising_expertise(self):
        words = self.app.net.ask("Why assigned WO-4120?")["answer"]
        self.assertIn("60 min slack", words)
        self.assertIn("6 touches", words)
        words = self.app.net.ask("Touches for SIM-M028 on WO-4120")["answer"]
        self.assertIn("9 posted touches", words)
        self.assertIn("off shift", words)
        net = self.app.view("following").net
        self.assertIn("86.7/100", net.ask("FGI score for 2031-03-18")["answer"])
        self.assertIn("89.3/100", net.ask("3rd shift score 2031-03-18")["answer"])
        self.assertIn("withheld", net.ask("1st shift score 2031-03-20")["answer"])
        self.assertIn("Monday", net.ask("Sunday 10pm credit date")["answer"])
        self.assertIn("Thursday", net.ask("Wednesday 10pm credit date")["answer"])
