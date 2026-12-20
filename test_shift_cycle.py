"""Evidence, identity and time boundaries for the synthetic shift workflow."""

import csv
import json
import sqlite3
import unittest
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

import etrac
from demo_shifts import SPAN, START
from shift_cycle import Archive, Assignment, Completion, Cut, Frozen, compare, track
from worklog import Conflict
from workspace import App


def keyed(rows, key="id"):
    return {r[key]: r for r in rows}


class MaterialTest(unittest.TestCase):
    def test_soi_is_the_job(self):
        with etrac.FEED.open() as f:
            fields = csv.DictReader(f).fieldnames
            self.assertEqual(
                fields,
                [
                    "etrac_id",
                    "part_number",
                    "part_name",
                    "line_number",
                    "soi",
                    "need_at",
                    "ecd",
                    "status",
                    "effective_at",
                    "recorded_at",
                ],
            )
        rows = etrac.current(START)
        self.assertEqual(len(rows), 5)
        for r in rows:
            self.assertEqual(r["soi"], r["job"])
            self.assertEqual(
                etrac.Operation(r["line_number"], r["job"]),
                etrac.demo_index()[r["job"]],
            )
        self.assertEqual((rows[0]["line_number"], rows[0]["soi"]), ("0201", "WO-4101"))

    def test_day_only_estimate_uses_site_calendar(self):
        record = etrac.read_feed()[0] | dict(ecd="2031-03-18")

        def estimated(t):
            return etrac.materialize(
                [record],
                etrac.demo_index(),
                etrac.minute(t),
                zone="America/Los_Angeles",
            )[0]

        self.assertEqual(estimated("2031-03-18T06:59Z")["ecd_state"], "Expected")
        self.assertEqual(estimated("2031-03-19T06:59Z")["ecd_state"], "Due today")
        later = estimated("2031-03-19T07:00Z")
        self.assertEqual(
            (later["ecd_state"], later["ecd"], later["active"]),
            ("Past ECD", "2031-03-18", True),
        )

    def test_bad_impact_or_revision_refused(self):
        r = etrac.read_feed()[0]
        for bad in (
            dict(line_number="201"),
            dict(soi=""),
            dict(soi="WO-4120"),
            dict(part_number=""),
            dict(status="estimated"),
            dict(recorded_at="2031-03-16T12:00"),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                etrac.materialize([r | bad], etrac.demo_index(), START)
        for second in (r, r | dict(part_number="OTHER"), r | dict(soi="WO-4102")):
            with self.assertRaises(ValueError):
                etrac.materialize([r, second], etrac.demo_index(), START)
        with self.assertRaises(ValueError):
            etrac.materialize([r], {"other": etrac.Operation("0201", "WO-4101")}, START)

    def test_estimate_received_and_reopened(self):
        def state(minutes, key):
            return keyed(etrac.current(START + minutes))[key]

        self.assertEqual(state(0, "PK-441")["ecd_state"], "Unknown")
        self.assertTrue(state(0, "PK-441")["active"])
        self.assertEqual(state(300, "PK-216")["ecd_state"], "Due now")
        self.assertEqual(state(301, "PK-216")["ecd_state"], "Past ECD")
        self.assertTrue(state(301, "PK-216")["active"])
        self.assertEqual(state(249, "PK-317")["ecd"], "2031-03-18T19:00+00:00")
        self.assertEqual(state(250, "PK-317")["ecd"], "2031-03-19T01:00+00:00")
        self.assertTrue(state(464, "PK-108")["active"])
        self.assertFalse(state(465, "PK-108")["active"])
        self.assertEqual(state(465, "PK-108")["effective_at"], "2031-03-18T13:36+00:00")
        self.assertFalse(state(899, "PK-613")["active"])
        self.assertTrue(state(900, "PK-613")["active"])

    def test_impact_level_receipts_removals_and_event_order(self):
        row = etrac.read_feed()[0]
        other = row | dict(etrac_id="PK-2", soi="WO-4102")
        removed = row | dict(
            status="removed",
            effective_at=etrac.stamp(START),
            recorded_at=etrac.stamp(START),
        )
        future = other | dict(
            status="received",
            effective_at=etrac.stamp(START + 10),
            recorded_at=etrac.stamp(START),
        )
        inputs = [row, other, removed, future]
        rows = etrac.materialize(inputs, etrac.demo_index(), START)
        self.assertEqual(
            rows, etrac.materialize(reversed(inputs), etrac.demo_index(), START)
        )
        self.assertEqual([r["soi"] for r in rows if r["active"]], ["WO-4102"])
        self.assertEqual(keyed(rows)["PK-108"]["ecd_state"], "Removed")
        self.assertFalse(
            any(
                r["active"]
                for r in etrac.materialize(inputs, etrac.demo_index(), START + 10)
            )
        )


class CloseTest(unittest.TestCase):
    a = Assignment("SOI-1", "A", "Team", ("One", "Two"), 110, 135, True, "0001")
    plan = Frozen(Cut(100, (("SOI-1", "A"), ("SOI-2", "A"))), 200, (a,), "sample")
    complete = Completion("SOI-1", "A", 189, 200)

    def test_boundary_credit_original_effort_and_unscheduled(self):
        for finished in (101, 200):
            c = Cut(
                200,
                (("SOI-3", "A"),),
                (
                    replace(self.complete, finished=finished),
                    Completion("SOI-2", "A", 110, 115),
                ),
            )
            r = compare(self.plan, c)
            self.assertEqual(
                (r["earned_minutes"], r["earned"], r["score"]), (50, 1, 100)
            )
            self.assertEqual((r["new_open"], r["unplanned"]), (["SOI-3"], ["SOI-2"]))
            self.assertEqual(r["outcomes"][0]["crew"], ("One", "Two"))
            self.assertEqual(r["outcomes"][0]["soi"], "SOI-1")

    def test_unknown_evidence_withholds_grade(self):
        for c in (
            Cut(200, ()),
            Cut(200, (("SOI-1", "Other"),)),
            Cut(200, (), (replace(self.complete, aircraft="Other"),)),
            Cut(200, (), (replace(self.complete, finished=100),)),
        ):
            r = compare(self.plan, c)
            self.assertEqual((r["earned"], r["unresolved"], r["score"]), (0, 1, None))
            self.assertIsNone(r["teams"][0]["score"])
        r = compare(self.plan, Cut(200, (("SOI-1", "A"),)))
        self.assertEqual((r["still_open"], r["unresolved"], r["score"]), (1, 0, 0))

    def test_bad_cut_refused(self):
        bad = (
            lambda: Cut(200, (), (self.complete, self.complete)),
            lambda: Cut(200, (("SOI-1", "A"),), (self.complete,)),
            lambda: Cut(199, (), (self.complete,)),
            lambda: Cut(200, (), (replace(self.complete, finished=201),)),
            lambda: compare(self.plan, Cut(201, ())),
            lambda: replace(self.plan, assignments=(self.a, self.a)),
            lambda: replace(self.plan, assignments=(replace(self.a, crew=()),)),
            lambda: replace(self.plan, assignments=(replace(self.a, end=210),)),
        )
        for invalid in bad:
            with self.assertRaises(ValueError):
                invalid()

    def test_provisional_evidence(self):
        early = replace(self.complete, finished=120, observed=155)

        def report(t, observations):
            return track(self.plan, t, observations, [], [], {})

        self.assertEqual(report(154, [early])["summary"]["gap_minutes"], 50)
        self.assertEqual(report(155, [early])["summary"]["on_time"], 1)
        for invalid in (
            [early, early],
            [replace(early, aircraft="Other")],
            [replace(early, finished=100)],
        ):
            with self.assertRaises(ValueError):
                report(155, invalid)
        for t in (99, 200):
            with self.assertRaises(ValueError):
                report(t, [])

    def test_all_active_shortages_on_one_soi(self):
        rows = [
            dict(id="T-1", job=self.a.job, active=True, name="First"),
            dict(id="T-2", job=self.a.job, active=True, name="Second"),
            dict(id="T-3", job=self.a.job, active=False, name="Removed"),
        ]
        r = track(self.plan, 125, [], [], rows, {})["rows"][0]
        self.assertEqual((r["state"], r["etracs"]), ("Blocked", ["T-1", "T-2"]))
        self.assertIn("First", r["reason"])
        self.assertIn("Second", r["reason"])
        self.assertNotIn("Removed", r["reason"])

    def test_archive_conflict_corruption_and_rollback(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "freeze.db"
            archive = Archive(path)
            self.assertEqual(archive.record([self.plan]), (self.plan,))
            with self.assertRaises(ValueError):
                archive.record([replace(self.plan, materials="changed")])
            with self.assertRaises(ValueError):
                archive.record([self.plan, Frozen(Cut(250, ()), 300, (), "later")])
            with closing(sqlite3.connect(path)) as db, db:
                self.assertEqual(
                    db.execute("SELECT count(*) FROM frozen_shifts").fetchone()[0], 1
                )
                db.execute("UPDATE frozen_shifts SET payload='{}'")
            with self.assertRaises(ValueError):
                Archive(path).record([self.plan])


class ReplayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.path = Path(tmp.name) / "workspace.db"
        cls.app = App(cls.path)
        cls.day = cls.app.data
        cls.second = cls.app.view("second").data
        cls.night = cls.app.view("night").data
        cls.following = cls.app.view("following").data

    def read(self, name, **query):
        return self.app.read("/api/v1/" + name, query)

    def test_frozen_dispatch_exact_and_distinct_from_forecast(self):
        for d in (self.day, self.second, self.night, self.following):
            dispatch = keyed(self.read("dispatch", shift=d["shift"])["items"])
            frozen = self.read("baseline", shift=d["shift"])
            assignments = keyed(frozen["assignments"], "soi")
            self.assertEqual(assignments.keys(), dispatch.keys())
            for k, j in dispatch.items():
                a = assignments[k]
                self.assertEqual(k, j["soi"])
                self.assertEqual(k, a["job"])
                for name in (
                    "aircraft",
                    "line_number",
                    "team",
                    "protected",
                    "start",
                    "end",
                ):
                    self.assertEqual(a[name], j[name])
                self.assertEqual(list(a["crew"]), j["crew"])
                self.assertEqual(a["minutes"], j["minutes"] * len(j["crew"]))
            self.assertTrue(
                set(
                    k["id"] for k in d["jobs"] if k["status"] != "This shift"
                ).isdisjoint(assignments)
            )
        self.assertEqual(
            sum(a["protected"] for a in self.day["frozen"]["assignments"]), 2
        )

    def test_adjacent_closure_and_distinct_next_assignments(self):
        for d, n, expected in (
            (self.day, self.second, (52, 45, 7, 86.0)),
            (self.second, self.night, (45, 39, 6, 85.9)),
            (self.night, self.following, (28, 21, 7, 77.4)),
        ):
            plan = d["frozen"]
            r = self.read("closure", shift=n["shift"], plan_id=plan["id"])
            self.assertEqual(r, n["last_close"])
            self.assertEqual(
                (r["opening"], r["closing"]), (plan["source"], n["frozen"]["source"])
            )
            self.assertEqual(
                (r["planned"], r["earned"], r["still_open"], r["score"]), expected
            )
            self.assertEqual(r["end"], n["cutoff"])
            self.assertEqual(r["score"], n["trend"][-1]["score"])
            for before, after in zip(plan["assignments"], r["outcomes"], strict=True):
                self.assertEqual({k: after[k] for k in before}, before)
            self.assertTrue(
                all(
                    r["job"] not in keyed(n["jobs"])
                    for r in r["outcomes"]
                    if r["state"] == "Completed"
                )
            )
        close = self.second["last_close"]
        self.assertEqual(
            (close["earned_minutes"], close["planned_minutes"]), (3870, 4500)
        )
        self.assertEqual(close["new_open"], ["WO-4340"])
        # The shortage removes this SOI from the next dispatch without completing it.
        self.assertEqual(
            keyed(close["outcomes"], "soi")["WO-4186"]["state"], "Still open"
        )
        self.assertEqual(keyed(self.second["jobs"])["WO-4186"]["status"], "Blocked")
        with self.assertRaises(ValueError):
            self.read("closure", plan_id=self.day["frozen"]["id"])

    def test_etrac_match_and_lifecycle(self):
        q = dict(line_number="0205", soi="WO-4186")
        self.assertEqual(self.read("etracs", **q)["items"], [])
        (row,) = self.read("etracs", shift="second", **q)["items"]
        self.assertEqual((row["job"], row["part_number"]), ("WO-4186", "PN-8613"))
        self.assertEqual(
            self.read("etracs", shift="second", line_number="205", soi="WO-4186")[
                "items"
            ],
            [],
        )
        self.assertEqual(
            self.read("jobs", shift="second", **q)["items"][0]["reason"], "parts"
        )
        self.assertEqual(self.read("dispatch", shift="second", **q)["items"], [])
        self.assertEqual(self.read("dispatch", **q)["items"][0]["id"], "WO-4186")
        self.assertEqual(self.read("dispatch", soi="WO-4101")["items"], [])
        night = self.read("dispatch", shift="second", soi="WO-4101")["items"]
        self.assertTrue(night[0]["protected"])
        self.assertEqual(
            keyed(self.following["etracs"])["PK-613"]["status"], "reopened"
        )
        self.assertEqual(keyed(self.following["jobs"])["WO-4186"]["reason"], "parts")

    def test_tracker_time_travel_and_plan_integrity(self):
        frozen = json.dumps(self.read("baseline"))

        def at(elapsed):
            return self.read("tracker", elapsed=str(elapsed))

        for t in (-1, SPAN, 10000, "xx"):
            with self.assertRaises(ValueError):
                at(t)
        self.assertEqual(at(0)["summary"]["confirmed"], 0)
        self.assertNotIn("PK-613", keyed(at(239)["materials"]))
        self.assertTrue(keyed(at(240)["materials"])["PK-613"]["active"])
        self.assertTrue(keyed(at(464)["materials"])["PK-108"]["active"])
        self.assertFalse(keyed(at(465)["materials"])["PK-108"]["active"])
        t = at(360)
        self.assertTrue(t["provisional"])
        self.assertEqual(t["plan_id"], self.day["frozen"]["id"])
        self.assertEqual(
            [
                t["summary"][k]
                for k in (
                    "planned",
                    "due",
                    "confirmed",
                    "late",
                    "blocked",
                    "gap_minutes",
                )
            ],
            [52, 33, 31, 2, 3, 180],
        )
        self.assertIn("WO-4141", keyed(t["rows"], "job")["WO-4144"]["reason"])
        self.assertEqual(at(SPAN - 1)["summary"]["confirmed"], 44)
        self.assertEqual(self.second["last_close"]["earned"], 45)
        self.assertEqual(frozen, json.dumps(self.read("baseline")))
        self.assertEqual(0, at(0)["summary"]["confirmed"])

    def test_history_visible_at_observation_time_only(self):
        for minute, n in ((249, 1), (250, 2)):
            r = self.read("etracs", elapsed=str(minute), etrac_id="PK-317")
            self.assertEqual(r["plan_id"], self.day["frozen"]["id"])
            self.assertTrue(r["provisional"])
            self.assertEqual(r["asof"], etrac.stamp(START + minute))
            self.assertEqual(len(r["items"][0]["history"]), n)
            self.assertEqual(
                r["items"][0],
                keyed(self.read("tracker", elapsed=str(minute))["materials"])["PK-317"],
            )
        r = self.read("etracs", part_number="PN-8613", elapsed="240")
        self.assertEqual(r["items"][0]["soi"], "WO-4186")
        self.assertFalse(self.read("etracs")["provisional"])
        for minute in (-1, True, 5.1, None, "", "480", "720"):
            for endpoint in ("tracker", "etracs"):
                with self.assertRaises(ValueError):
                    self.read(endpoint, elapsed=minute)

    def test_assistant_distinguishes_cutoff_tracker_and_estimate(self):
        def ask(question, **options):
            return self.app.write("/api/v1/ask", dict(question=question, **options))

        r = ask("Which SOI is affected by PN-8108 on line 0201?")
        self.assertEqual(r["source"], "materials")
        self.assertIn("SOI WO-4101", r["answer"])
        self.assertIn("ECD 2031-03-18T14:00", r["answer"])
        self.assertIn("No matching", ask("PN-8108 on line 0202")["answer"])
        self.assertIn("No matching", ask("PN-8613", elapsed=239)["answer"])
        self.assertIn("WO-4186", ask("PN-8613", elapsed=240)["links"])
        self.assertIn(
            "PK-613", ask("What parts impact WO-4186?", elapsed=360)["answer"]
        )
        self.assertIn("unconfirmed", ask("Has PK-108 arrived?", elapsed=464)["answer"])
        self.assertIn(
            "received recorded", ask("Has PK-108 arrived?", elapsed=465)["answer"]
        )
        r = ask("What needs intervention?", elapsed=360)
        self.assertEqual(r["source"], "intrashift")
        self.assertIn("31 confirmed", r["answer"])
        self.assertIn("WO-4186", r["links"])
        with self.assertRaises(ValueError):
            ask("How are we doing?", elapsed=720)

    def test_reports_separate_and_no_backdating(self):
        k = "WO-4141"
        p = dict(
            revision=self.day["revision"],
            job=k,
            actor=self.app.net.jobs[k]["crew"][0],
            version=0,
            state="Acknowledged",
            elapsed=350,
        )
        prior = self.read("tracker", elapsed="360")["summary"]
        v = self.app.log.handoff(p)["version"]
        reported = p | dict(version=v, state="Completion reported", elapsed=355)
        self.app.log.handoff(reported)
        with self.assertRaises(Conflict):
            self.app.log.handoff(p | dict(job="WO-4144", elapsed=350))
        with self.assertRaises(Conflict):
            self.app.view("second").log.handoff(p)
        for elapsed, state in (
            (349, None),
            (350, "Acknowledged"),
            (354, "Acknowledged"),
            (355, "Completion reported"),
        ):
            t = self.read("tracker", elapsed=str(elapsed))
            r = keyed(t["rows"], "job")[k]
            self.assertEqual((r["state"], r["reported"]), ("Overdue", state))
        self.assertEqual(self.read("tracker", elapsed="360")["summary"], prior)
        self.assertEqual(self.read("handoffs", shift="second"), [])
        restarted = App(self.path, shift="second")
        self.assertEqual(restarted.data, self.second)
        self.assertEqual(
            keyed(restarted.data["last_close"]["outcomes"], "soi")[k]["state"],
            "Still open",
        )


if __name__ == "__main__":
    unittest.main()
