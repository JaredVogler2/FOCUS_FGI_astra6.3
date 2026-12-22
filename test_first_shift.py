"""Rehearse the public first-shift lesson against the shipping synthetic evidence."""

from datetime import datetime
from unittest import TestCase
from zoneinfo import ZoneInfo

from forward_release import get


def eastern(iso):
    return (
        datetime.fromisoformat(iso)
        .astimezone(ZoneInfo("America/New_York"))
        .strftime("%Y-%m-%d %H:%M")
    )


class FirstShift(TestCase):
    job = "A00-0180"

    @classmethod
    def setUpClass(cls):
        cls.opening = get("outlook", {"scene": "busy"})

    def observation(self, minute):
        data = get("outlook/tracker", {"scene": "busy", "elapsed": str(minute)})
        for key in (
            "scenario",
            "scene",
            "revision",
            "method",
            "plan_id",
            "availability_revision",
            "forecast_revision",
            "cutoff",
        ):
            self.assertEqual(data[key], self.opening[key])
        self.assertTrue(data["synthetic"])
        self.assertEqual(data["level"], "fgi")
        self.assertEqual(data["elapsed"], minute)
        self.assertEqual(data["closed"], minute == 480)
        rows = [row for row in data["items"] if row["job"] == self.job]
        self.assertEqual(len(rows), 1)
        job = rows[0]
        self.assertEqual(job["soi"], self.job)
        self.assertTrue(job["protected"])
        self.assertEqual(list(job["bemsids"]), ["SIM-P401"])
        self.assertEqual(eastern(job["start"]), "2031-01-02 06:15")
        self.assertEqual(eastern(job["end"]), "2031-01-02 07:45")
        return data, job

    def test_opening_and_mechanic_lookup(self):
        data, job = self.observation(0)
        self.assertEqual(eastern(data["asof"]), "2031-01-02 06:00")
        self.assertEqual(data["shift_number"], 1)
        self.assertEqual(data["planned"], self.opening["next_shift"])
        self.assertEqual(job["state"], "Upcoming")
        for query in ("SIM-P401", self.job):
            page = get(
                "outlook/forecast", {"scene": "busy", "status": "Committed", "q": query}
            )
            self.assertEqual(data["plan_id"], page["plan_id"])
            self.assertIn(self.job, [row["job"] for row in page["items"]])
            for row in page["items"]:
                self.assertEqual(row["status"], "Committed")
                self.assertFalse(row["conditional"])

    def test_manager_card_matches_original_close_only(self):
        for scene in (
            "initial",
            "quiet",
            "busy",
            "late",
            "removal",
            "fallback",
            "recovery",
        ):
            with self.subTest(scene=scene):
                snapshot = get("outlook", {"scene": scene})
                closed = get("outlook/performance", {"scene": scene})["results"]
                prior = snapshot["previous"]
                if scene == "initial":
                    self.assertIsNone(prior)
                    self.assertIsNone(closed)
                    continue
                selected = [t["plan_id"] for t in closed["trend"] if t["selected"]]
                self.assertEqual(selected, [prior["plan_id"]])
                self.assertNotEqual(prior["plan_id"], snapshot["plan_id"])
                self.assertEqual(closed["level"], "fgi")
                self.assertEqual(closed["summary"]["planned"], prior["planned"])
                self.assertEqual(closed["score"], prior["score"])

    def test_intrashift_observation_and_close(self):
        before, provisional = self.observation(465)
        self.assertEqual(eastern(before["asof"]), "2031-01-02 13:45")
        self.assertIsNone(before["score"])
        self.assertEqual(provisional["state"], "Due unconfirmed")
        self.assertIsNotNone(provisional["review_order"])
        self.assertIsNone(provisional["observed"])
        after, closed = self.observation(480)
        self.assertEqual(eastern(after["asof"]), "2031-01-02 14:00")
        self.assertEqual(closed["state"], "Completed")
        self.assertEqual(closed["observed"], after["asof"])
        self.assertNotEqual(closed["finished"], closed["observed"])

    def test_next_snapshot_grades_original_scope(self):
        close, _ = self.observation(480)
        next_cut = get("outlook/performance", {"scene": "late"})
        result = next_cut["results"]
        self.assertEqual(next_cut["shift_number"], 2)
        self.assertEqual(next_cut["closed_through"], "busy")
        self.assertEqual(result["level"], "fgi")
        self.assertTrue(result["coverage"]["complete"])
        selected = [s for s in result["trend"] if s["selected"]]
        self.assertEqual([s["plan_id"] for s in selected], [close["plan_id"]])
        self.assertEqual(eastern(selected[0]["closed_at"]), eastern(close["asof"]))
        self.assertEqual(selected[0]["shift_number"], 1)
        self.assertEqual(result["summary"]["B"], close["planned_minutes"])
        self.assertEqual(result["summary"]["P"], close["earned_minutes"])
        self.assertEqual(
            (close["earned_minutes"], close["planned_minutes"]), (720, 35145)
        )
        self.assertEqual(result["score"], close["score"])
        self.assertEqual(result["score"], 2.0)
