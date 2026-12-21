"""The provisional CI view must agree with its own immutable opening and observed ledger."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from demo_shifts import SHIFTS
from inspection_demo import IMPACT, snapshot
from inspection_view import outlook, view
from workspace import App


class InspectionViewTests(unittest.TestCase):
    def test_conservation_throughout_the_four_shifts(self):
        for i, shift in enumerate(SHIFTS):
            first = view(shift)
            frozen = snapshot(i)[2]
            self.assertEqual(first["current"], first["opening"])
            self.assertEqual(len(first["items"]), 9)
            self.assertEqual(first["plan_id"], frozen.id)
            for elapsed in (
                0,
                14,
                15,
                60,
                89,
                90,
                109,
                110,
                120,
                179,
                180,
                225,
                230,
                339,
                340,
                360,
                419,
                420,
                479,
            ):
                at = view(shift, elapsed)
                self.assertEqual(at["opening_revision"], frozen.inspection_revision)
                self.assertEqual(at["opening"], first["opening"])
                self.assertEqual(at["plan_id"], first["plan_id"])
                self.assertEqual(at["forecast"], first["forecast"])
                self.assertEqual(at["provisional"], bool(elapsed))
                self.assertNotIn("~ci/", json.dumps(at))
                for assignment, observed in zip(
                    frozen.assignments, at["assignments"], strict=True
                ):
                    for k, v in assignment.public().items():
                        self.assertEqual(observed[k], v)
                for k, total in at["current"].items():
                    self.assertEqual(total, sum(x["current"][k] for x in at["items"]))
                for x in at["items"]:
                    state = x["current"]
                    self.assertEqual(state["issued"], len(x["tags"]))
                    self.assertEqual(
                        state["issued"],
                        state["open"] + state["resolved"] + state["cancelled"],
                    )
                    self.assertEqual(
                        state["issued"] + state["estimated"] + state["released"],
                        x["expected"] + state["excess"],
                    )
                    self.assertEqual(
                        state["actual_minutes"],
                        sum(t["minutes"] for t in x["tags"] if t["state"] == "open"),
                    )
                    self.assertEqual(
                        state["estimated_minutes"],
                        x["minutes_per_estimate"] * state["estimated"],
                    )
        self.assertEqual(view("day")["current"]["estimated"], 270)

    def test_no_early_credit_and_explicit_release(self):
        def state(shift, when):
            return view(shift, when)["items"][0]["current"]

        self.assertEqual(state("day", 225)["resolved"], 0)
        self.assertEqual(state("day", 230)["resolved"], 4)
        self.assertEqual(state("day", 339)["open"], 8)
        partial = state("day", 340)
        self.assertEqual(
            (partial["open"], partial["estimated"], partial["actual_minutes"]),
            (7, 18, 660),
        )
        self.assertEqual(state("second", 89), partial)
        posted = state("second", 90)
        self.assertEqual(
            (posted["released"], posted["estimated"], posted["open"]), (18, 0, 7)
        )
        self.assertFalse(posted["can_validate"])
        self.assertFalse(state("second", 419)["can_validate"])
        self.assertTrue(state("second", 420)["can_validate"])
        self.assertEqual(view("second", 420)["appointments"][0]["soi"], "CHECK-02")
        night = view("night")
        self.assertEqual(night["credit_date"], "2031-03-19")
        self.assertEqual(night["shift_number"], 3)
        self.assertEqual(night["appointments"][0]["phase"], "revalidation")
        self.assertEqual(night["items"][1]["opening"]["excess"], 4)
        self.assertEqual(len(night["items"][1]["tags"]), 34)
        self.assertIsNone(night["appointments"][0]["observed"])
        self.assertIsNotNone(view("night", 60)["appointments"][0]["observed"])
        self.assertEqual(state("night", 60)["phase"], "Ready to close")
        self.assertNotIn("CHECK-01", {r["soi"] for r in night["assignments"]})
        self.assertIn("CHECK-01", {r["soi"] for r in view("following")["assignments"]})
        self.assertEqual(state("following", 45)["phase"], "Closed")

    def test_cutoff_forecast_and_etrac_are_separate_from_provisional_facts(self):
        f = view("day")["forecast"]
        self.assertGreater(f["delta_minutes"], 0)
        self.assertEqual(
            f["delta_units"], f["fleet_penalty"] - f["without_estimates_penalty"]
        )
        self.assertFalse(view("day", 119)["materials"])
        first = view("second")
        tag = next(t for t in first["items"][0]["tags"] if t["soi"] == IMPACT)
        self.assertFalse(tag["committed"])
        self.assertEqual(tag["blocked_at_cutoff"], "parts")
        for t in (0, 60, 109, 110, 330):
            now = view("second", t)
            (impact,) = now["materials"]
            self.assertEqual(impact["active"], t < 110)
            self.assertEqual(impact["line_number"], "0901")
            self.assertEqual(impact["soi"], IMPACT)
            self.assertIsNone(now["forecast"]["fleet_penalty"])
            self.assertIsNone(now["forecast"]["delta_units"])
            self.assertIsNone(now["forecast"]["release"])
            self.assertNotIn(IMPACT, {r["soi"] for r in now["assignments"]})
        self.assertIsNotNone(view("night")["forecast"]["release"])

    def test_adjacent_cut_excludes_estimates_and_inspection_duties(self):
        self.assertIsNone(view("day")["previous"])
        for i in range(1, len(SHIFTS)):
            prev = view(SHIFTS[i - 1], 479)
            closed = view(SHIFTS[i])["previous"]
            self.assertEqual(closed["plan_id"], prev["plan_id"])
            self.assertEqual(closed["planned"], len(prev["assignments"]))
            self.assertEqual(
                closed["planned_minutes"],
                sum(a["minutes"] for a in prev["assignments"]),
            )
            self.assertEqual(
                closed["earned"],
                sum(a["state"] == "Confirmed" for a in prev["assignments"]),
            )
        self.assertIn(IMPACT, view("night")["previous"]["unplanned"])

    def test_customer_allowlist(self):
        for shift in SHIFTS:
            data = outlook(shift)
            self.assertEqual(data["revision"], view(shift)["revision"])
            self.assertEqual(len(data["items"]), 9)
            for bad in (
                "CI-",
                "CHECK-",
                "crew",
                "penalty",
                "estimates",
                "rate",
                "bemsid",
                "P12",
                "plan_id",
                "minutes",
            ):
                self.assertNotIn(bad, json.dumps(data))

    def test_http_and_guide_use_the_same_time_and_scenario(self):
        with TemporaryDirectory() as tmp:
            app = App(Path(tmp) / "test.db")
            for bad in (True, 0.5, 480, -1, "", "３", "10.0", "now"):
                with self.assertRaises(ValueError):
                    app.read("/api/v1/inspections", {"elapsed": bad})
            with self.assertRaises(ValueError):
                app.read("/api/v1/inspections/customer", {"elapsed": "1"})
            with self.assertRaises(ValueError):
                app.read("/api/v1/inspections", {"minute": "230"})
            d = app.read("/api/v1/inspections", {"shift": "day", "elapsed": "360"})
            self.assertNotEqual(app.frozen.id, d["plan_id"])
            self.assertEqual(d["revision"], view("day", 360)["revision"])

            def ask(q, **kw):
                return app.write("/api/v1/ask", dict(question=q, **kw))

            self.assertIn(
                "270 estimates", ask("How many customer inspections?")["answer"]
            )
            r = ask("CHECK-01", elapsed=360)
            self.assertIn("7 open, 18 estimated", r["answer"])
            self.assertEqual(r["revision"], d["revision"])
            self.assertIn(
                "SIM-P12",
                ask("Which part?", context=r["context"], elapsed=360)["answer"],
            )
            self.assertNotIn("SIM-P12", ask(IMPACT, elapsed=60)["answer"])
            self.assertNotEqual(
                ask("Trace WO-4111", context=r["context"])["source"], "inspections"
            )
            self.assertEqual(
                app.read("/api/v1/inspections/customer", {"shift": "night"}),
                outlook("night"),
            )
            self.assertEqual(
                app.read("/api/v1/inspections", {"shift": "night"}), view("night")
            )
