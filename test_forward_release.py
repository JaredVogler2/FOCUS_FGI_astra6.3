"""Evidence boundaries of the arrival outlook, dispatcher and guide."""

from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from fleet_explain import query
from fleet_source import SCENES
from forward_archive import load_index
from forward_decision import ROOT, summary
from forward_release import get, replay


class ArrivalOutlook(TestCase):
    def test_each_cut_has_one_plan_and_all_relevant_jobs(self):
        model = replay()
        for name in SCENES:
            args = {"scene": name}
            with self.subTest(name=name):
                view = get("outlook", args)
                firm = get("outlook/dispatch", args)
                parts = get("outlook/parts", args)
                self.assertEqual(view["availability"], parts["availability"])
                self.assertEqual(view["finished"], view["eligible"])
                self.assertEqual(view["priced"], view["eligible"] - (name == "late"))
                self.assertEqual(view["penalty"] is None, name == "late")
                self.assertEqual(view["placed"], view["open"])
                self.assertFalse(view["blocked"])
                self.assertEqual(view["plan_id"], firm["id"])
                self.assertEqual(
                    view["availability_revision"], firm["availability_revision"]
                )
                self.assertTrue(
                    model.pending[name].isdisjoint(
                        p["job"] for p in firm["assignments"] + firm["appointments"]
                    )
                )
                self.assertEqual(view["next_shift"], len(firm["assignments"]))
                self.assertIn(firm["id"].encode(), get("outlook/board", args))
                for p in view["availability"]["parts"]:
                    self.assertTrue(
                        all(
                            SCENES.index(t["scene"]) <= SCENES.index(name)
                            for t in p["history"]
                        )
                    )
                    self.assertEqual(p["history"][-1]["scheduled"], p["scheduled"])
        busy = get("outlook", {})
        self.assertEqual(busy["scene"], "busy")
        self.assertEqual((busy["baseline"], busy["rework"]), (30000, 20000))
        self.assertEqual(busy["finished"], 30)

    def test_dates_revision_actual_and_unknown_price(self):
        def entry(scene):
            info = get("outlook/parts", dict(scene=scene))["availability"]
            self.assertEqual(info["cap_days"], 21)
            return next(p for p in info["parts"] if p["impact"] == "SIM-LONG")

        busy = entry("busy")
        self.assertEqual(busy["ecd"], "2031-02-12")
        self.assertEqual(busy["used_at"], "2031-01-23T11:00+00:00")
        self.assertEqual(busy["basis"], "3-week cap")
        self.assertIsNone(busy["actual_arrival"])
        self.assertEqual(len(busy["history"]), 1)
        late = entry("late")
        self.assertEqual(late["used_at"], "2031-01-10T05:00+00:00")
        self.assertFalse(late["capped"])
        self.assertEqual(late["history"][0], busy["history"][0])
        arrived = entry("removal")
        self.assertIsNone(arrived["used_at"])
        self.assertEqual(arrived["actual_arrival"], "2031-01-03T02:30+00:00")
        self.assertFalse(arrived["restricted"])
        unknown = get("outlook", dict(scene="late"))
        self.assertEqual(
            (unknown["eligible"], unknown["finished"], unknown["priced"]), (28, 28, 27)
        )
        self.assertIsNone(unknown["change"])
        self.assertIsNone(unknown["penalty"])
        self.assertGreater(unknown["subtotal"], 0)

    def test_tracker_uses_the_same_reporting_units_as_closed_performance(self):
        for scene, after in [("quiet", "busy"), ("busy", "late")]:

            def observed(at=360, **opts):
                return get("outlook/tracker", dict(scene=scene, elapsed=at, **opts))

            view = get("outlook", dict(scene=scene))
            opening = get("outlook/dispatch", dict(scene=scene))
            full = observed()
            self.assertEqual(
                full["units"]["superintendent"], [f"Position {view['shift_number']}"]
            )
            self.assertEqual(full["plan_id"], opening["id"])
            self.assertEqual(full["teams"], full["units"]["team"])
            self.assertIsNone(full["score"])
            self.assertEqual(
                full["to_review"],
                sum(x["review_order"] is not None for x in full["items"]),
            )
            risks = {p["aircraft"]: p["delay_480"] for p in view["aircraft"]}
            self.assertTrue(
                all(x["delay_480"] == risks[x["aircraft"]] for x in full["items"])
            )
            if scene == "quiet":
                self.assertEqual(full["credit_date"], "2031-01-02")
                self.assertEqual(full["shift_number"], 3)
                self.assertEqual(full["units"]["superintendent"], ["Position 3"])
            for level, choices in full["units"].items():
                all_jobs = []
                for unit in choices:
                    selected = dict(level=level, unit=unit)
                    data = observed(**selected)
                    self.assertEqual((data["level"], data["unit"]), (level, unit))
                    self.assertEqual(
                        data["organization_model"], full["organization_model"]
                    )
                    if level == "team":
                        self.assertEqual(observed(team=unit), data)
                    self.assertIsNone(data["score"])
                    self.assertEqual(data["plan_id"], opening["id"])
                    self.assertEqual(
                        sorted(
                            x["review_order"]
                            for x in data["items"]
                            if x["review_order"] is not None
                        ),
                        list(range(1, data["to_review"] + 1)),
                    )
                    all_jobs.extend(x["job"] for x in data["items"])
                    closed = observed(480, **selected)
                    perf = get(
                        "outlook/performance",
                        dict(scene=after, opening=scene, **selected),
                    )["results"]
                    self.assertEqual(closed["planned"], perf["summary"]["planned"])
                    self.assertEqual(closed["planned_minutes"], perf["summary"]["B"])
                    self.assertEqual(closed["score"], perf["score"])
                    self.assertEqual(closed["plan_id"], opening["id"])
                self.assertCountEqual(
                    all_jobs, [a["job"] for a in opening["assignments"]]
                )
            for invalid in (
                dict(level="mbu"),
                dict(unit="Assembly"),
                dict(level="team", unit="unknown"),
                dict(level="superintendent", unit="Position 9"),
                dict(level="mbu", unit="Assembly", team="work"),
            ):
                with self.assertRaises(ValueError):
                    observed(**invalid)
            self.assertEqual(get("outlook/dispatch", dict(scene=scene)), opening)

    def test_intra_shift_arrival_correction_does_not_rewrite_plan(self):
        for scene, field, expected in [
            ("busy", "ecd", "2031-01-10"),
            ("late", "actual_arrival", "2031-01-03T02:30+00:00"),
        ]:
            start = get("outlook/dispatch", {"scene": scene})
            for elapsed in [464, 465, 479, 480]:
                tracker = get("outlook/tracker", dict(scene=scene, elapsed=elapsed))
                self.assertEqual(tracker["plan_id"], start["id"])
                self.assertEqual(tracker["planned"], len(start["assignments"]))
                current = next(
                    p for p in tracker["live_parts"] if p["part"] == "SIM-VALVE"
                )
                self.assertEqual(current["changed"], elapsed >= 465)
                self.assertEqual(current[field] == expected, elapsed >= 465)
                if elapsed < 480:
                    self.assertIsNone(tracker["score"])
                else:
                    self.assertTrue(tracker["closed"])
            self.assertEqual(start, get("outlook/dispatch", dict(scene=scene)))

    def test_dependencies_filter_and_question_context(self):
        view = get("outlook", {})
        self.assertEqual(
            get("outlook/forecast", dict(status="Conditional"))["total"],
            view["availability"]["conditional_sois"],
        )
        for search in ["SIM-VALVE", "SIM-LONG", "A29-0141"]:
            (item,) = get("outlook/forecast", dict(status="Conditional", q=search))[
                "items"
            ]
            self.assertTrue(item["conditional"])
            self.assertEqual(
                (item["job"], item["line_number"], item["status"]),
                ("A29-0141", "0029", "Forecast"),
            )
        successor = get("outlook/job", dict(key="A13-0142"))
        self.assertEqual(successor["node"]["state"], "Conditional forecast")
        self.assertEqual(successor["conditions"]["parts"][0]["soi"], "A13-0141")
        self.assertEqual(successor["predecessors"][0]["job"], "A13-0141")
        for text, context, expected in [
            ("Fleet plan busy ECD cap", "", "2031-01-23 06:00 ET"),
            ("What is blocking A13-0142?", "outlook:busy", "SIM-PART"),
            ("Which part?", "outlook:late", "Overdue"),
            ("Any change for line 0029?", "outlook:removal", "Actual arrival"),
            ("How much better?", "outlook:late", "Fleet total unknown"),
        ]:
            answer = query(text, context)
            self.assertIn(expected, answer["answer"])
            self.assertEqual(answer["source"], "outlook")
            result = replay().row(answer["context"].split(":")[1])
            self.assertEqual(answer["availability_revision"], result["availability_id"])
        with self.assertRaises(ValueError):
            get("outlook/forecast", dict(status="Conditional", focus="critical"))
        with self.assertRaises(ValueError):
            get("outlook/parts", dict(when="future"))

    def test_linked_work_is_scoped_to_the_correct_plan_and_part(self):
        for scene in ("busy", "late", "removal"):
            expected = get("outlook", {"scene": scene})
            self.assertIsNone(get("outlook/parts", {"scene": scene})["effect"])
            for p in expected["availability"]["parts"]:
                arg = {"scene": scene, "impact": p["impact"]}
                data = get("outlook/parts", arg)
                for key in ("plan_id", "availability_revision", "forecast_revision"):
                    self.assertEqual(data[key], expected[key])
                row = data["effect"]
                self.assertEqual(row["total"], p["successors"] + 1)
                self.assertEqual(row["items"][0]["key"], p["soi"])
                self.assertEqual(row["items"][0]["start"], p["scheduled"])
                self.assertEqual(
                    row["waiting_on_part"], row["total"] if scene != "removal" else 0
                )
                self.assertEqual(sum(row["by_aircraft"].values()), row["total"])
                self.assertEqual(
                    row["items"][1:],
                    get("outlook/parts", arg | {"offset": "1"})["effect"]["items"],
                )
                if scene == "busy" and p["capped"]:
                    self.assertIn("A29 · open review", row["items"][0]["holds"])
                    self.assertTrue(
                        all(
                            x["conditional"] and not x["committed"]
                            for x in row["items"]
                        )
                    )
        related = query("Which jobs depend on the valve?", "outlook:busy")
        self.assertIn("linked SOIs wait on SIM-LONG", related["answer"])
        self.assertIn("A29 · open review", related["answer"])
        self.assertIn("A29-0142", related["jobs"])
        self.assertNotIn("A13-0141", related["jobs"])
        after = query("Linked work for line 0029", "outlook:removal")
        self.assertIn("0 of ", after["answer"])
        for arg in (
            {"scene": "quiet", "impact": "SIM-LONG"},
            {"offset": "3"},
            {"impact": "A29-0141"},
            {"impact": "SIM-LONG", "offset": "-1"},
        ):
            with self.assertRaises(ValueError):
                get("outlook/parts", arg)

    def test_immutable_conditional_index(self):
        _, doc = summary()
        original = json.loads((ROOT / "conditions.json").read_bytes())
        with TemporaryDirectory() as tmp:
            altered = deepcopy(original)
            altered["busy"].pop()
            (Path(tmp) / "conditions.json").write_text(json.dumps(altered))
            with self.assertRaises(ValueError):
                load_index(Path(tmp), doc)
        a = get("outlook", {})
        a["availability"]["parts"][0]["history"].clear()
        self.assertTrue(get("outlook", {})["availability"]["parts"][0]["history"])
