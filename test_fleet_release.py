"""Protect the public replay and the selected policy entry point."""

from copy import copy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fleet_cases import six_aircraft
from fleet_crew import CrewPolicy, Evidence
from fleet_explain import query
from fleet_plan import recommend
from fleet_release import ArtifactError, FILES, get, replay, check_artifact, exposure
from fleet_source import SCENES
from verify import verify


class ReleaseTests(unittest.TestCase):
    def test_executable_selection(self):
        model = replay()
        c = six_aircraft()
        observed = []

        def observe(name, p):
            self.assertTrue(verify(c, p))
            observed.append(p.total)
            # A consumer cannot corrupt the scheduler's retained incumbent.
            p.penalties.clear()
            p.work.clear()

        result = recommend(
            c, Evidence(c.cutoff, []), CrewPolicy(75), on_verified=observe
        )
        self.assertEqual(model.selected, result.method)
        self.assertEqual(result.economic.status, "OPTIMAL")
        self.assertTrue(verify(c, result.staffed))
        self.assertEqual((observed[0], observed[-1]), (3600, 2925))
        self.assertEqual(result.staffed.total, result.bound.total)
        self.assertEqual(result.verified_opportunities, 0)

    def test_prices_and_unknowns(self):
        for cut in SCENES:
            s = get("economics", dict(scene=cut))
            self.assertEqual(s["scene"], cut)
            planes = s["aircraft"]
            self.assertEqual(len(planes), 30)
            self.assertEqual(
                [x["method"] for x in s["comparison"]],
                ["baseline", "delay", "search", "capacity", "closeout", "restart"],
            )
            for x in s["comparison"]:
                entries = [a["alternatives"][x["method"]] for a in planes]
                self.assertEqual(
                    sum(e["penalty"] for e in entries if e["penalty"] is not None),
                    x["subtotal"],
                )
                self.assertEqual(
                    sum(e["penalty"] is not None for e in entries), x["priced"]
                )
                self.assertEqual(x["penalty"] is None, s["penalty"] is None)
            for a in planes:
                self.assertEqual(
                    a["alternatives"]["baseline"],
                    dict(penalty=a["before"], finish=a["prior_finish"]),
                )
                self.assertEqual(
                    a["alternatives"][s["method"]],
                    dict(penalty=a["penalty"], finish=a["finish"]),
                )
            self.assertEqual(
                sum(a["status"] == "in_scope" for a in planes), s["eligible"]
            )
            self.assertEqual(
                sum(a["penalty"] for a in planes if a["penalty"] is not None),
                s["subtotal"],
            )
            self.assertEqual(
                sum(a["change"] for a in planes if a["change"] is not None),
                s["known_change"],
            )
            if cut in ("busy", "late"):
                self.assertIsNone(s["change"])
                self.assertIsNone(s["penalty"])
                self.assertIsNone(s["bound"])
                self.assertLess(s["priced"], s["eligible"])
            else:
                self.assertEqual(s["penalty"], s["subtotal"])
                self.assertGreaterEqual(s["penalty"], s["bound"])
            if cut == "quiet":
                self.assertEqual(s["cutoff"], "2031-01-01T22:00-05:00")
                self.assertEqual(s["credit_date"], "2031-01-02")
                self.assertEqual(
                    [a["aircraft"] for a in planes if a["status"] != "in_scope"],
                    ["A28", "A29"],
                )

    def test_milestone_sensitivity_is_not_a_job_cost(self):
        from etrac import minute

        term = dict(
            basis="original_744",
            day_offset=0,
            minute_of_day=0,
            lag=60,
            curve=((0, 2), (180, 10), (500, 4)),
        )
        finish = minute("2031-01-01T02:00-05:00")
        # Includes the handoff once. The revised admission day cannot reset the price.
        inputs = (term, "2031-01-01", "2031-01-02")
        self.assertEqual(exposure(*inputs, finish, 240), 60 * 2 + 320 * 10 + 100 * 4)
        self.assertIsNone(exposure(*inputs, finish, None))
        self.assertIsNone(exposure(*inputs, None, None))
        with self.assertRaises(ValueError):
            exposure(*inputs, finish, 0)
        for cut in SCENES:
            snapshot = get("economics", dict(scene=cut))
            for row in snapshot["aircraft"]:
                self.assertEqual(row["penalty"] is None, row["delay_480"] is None)
            ranked = sorted(
                [r for r in snapshot["aircraft"] if r["delay_480"] is not None],
                key=lambda x: (-x["delay_480"], x["aircraft"]),
            )
            reply = query("Which has the most exposure?", f"economics:{cut}")
            self.assertEqual(reply["links"], [r["aircraft"] for r in ranked[:3]])

    def test_committed_work_filters(self):
        params = dict(scene="removal")
        model = get("economics", params)
        for key in ("critical", "protected", "development", "unknown"):
            matches = get("economics/forecast", params | dict(focus=key))
            if key == "protected":
                self.assertEqual(matches["total"], model["protected"])
            elif key != "unknown":
                self.assertGreater(matches["total"], 0)
            for row in matches["items"]:
                self.assertEqual(row["status"], "Committed")
                p = row["preference"]
                self.assertEqual(p["protected"], key == "protected")
                if key == "critical":
                    self.assertLess(p["slack_minutes"], p["training_minutes"])
                elif key == "development":
                    self.assertIsNotNone(p["verified_alternative"])
                    self.assertGreaterEqual(p["slack_minutes"], p["training_minutes"])
                elif key == "unknown":
                    self.assertIsNone(p["slack_minutes"])
        for invalid in (
            dict(focus="experience"),
            dict(focus="protected", status="Blocked"),
        ):
            with self.assertRaises(ValueError):
                get("economics/forecast", params | invalid)

    def test_receipt_lifecycle(self):
        expected = dict(
            initial=None,
            quiet=None,
            busy="Expected",
            late="Past ECD",
            removal="Received",
            fallback="Received",
            recovery="Received",
        )
        for cut, state in expected.items():
            with self.subTest(cut=cut):
                record = get("economics", dict(scene=cut))
                impact = record["impact"]
                if state is None:
                    self.assertIsNone(impact)
                    continue
                self.assertEqual(impact["ecd_state"], state)
                self.assertEqual(
                    (impact["soi"], impact["line_number"], impact["part_number"]),
                    ("A13-0141", "0013", "SIM-PART"),
                )
                self.assertEqual(impact["active"], state != "Received")
                self.assertEqual(len(impact["history"]), 1 if impact["active"] else 2)
                self.assertEqual(impact["status"], record["part"])
        for cut in ("busy", "late", "removal"):
            result = query("Which ETRAC?", f"economics:{cut}")
            self.assertIn("0013", result["answer"])
            self.assertIn("A13-0141", result["answer"])
            self.assertEqual(result["links"], ["A13"])

    def test_frozen_intrashift_and_adjacent_close(self):
        from etrac import minute

        model = replay()
        baseline = model.frozen("busy")
        items = {a["job"]: a for a in baseline["assignments"]}
        closing = model.row("late")["closure"]

        def observe(t, **kw):
            return get("economics/tracker", dict(scene="busy", elapsed=t, **kw))

        for t in [0, 360, 479, 480]:
            record = observe(str(t))
            self.assertEqual(record["plan_id"], baseline["id"])
            self.assertEqual(minute(record["asof"]), minute(record["cutoff"]) + t)
            self.assertEqual(record["planned"], len(items))
            self.assertEqual(record["closed"], t == 480)
            self.assertEqual({r["job"] for r in record["items"]}, items.keys())
            for r in record["items"]:
                for k in (
                    "soi",
                    "line_number",
                    "team",
                    "aircraft",
                    "bemsids",
                    "start",
                    "end",
                    "protected",
                ):
                    self.assertEqual(r[k], items[r["job"]][k])
                if r["observed"]:
                    self.assertLessEqual(minute(r["observed"]), minute(record["asof"]))
            if record["closed"]:
                self.assertEqual(record["score"], closing["score"])
                self.assertEqual(record["confirmed"], closing["earned"])
                self.assertEqual(
                    record["due_unconfirmed"],
                    closing["still_open"] + closing["unresolved"],
                )
            else:
                self.assertIsNone(record["score"])
        team = next(iter(items.values()))["team"]
        filtered = observe(120, team=team)
        self.assertTrue(filtered["items"])
        self.assertTrue(all(r["team"] == team for r in filtered["items"]))
        self.assertEqual(model.frozen("busy"), baseline)
        self.assertIn(
            "Provisional", query("Tracker at minute 300", "economics:busy")["answer"]
        )
        self.assertIn("Shift close", query("Shift close", "economics:busy")["answer"])
        for t in [True, -1, 481, 99.9, "２", "380.0"]:
            with self.assertRaises(ValueError):
                observe(t)
        with self.assertRaises(ValueError):
            observe(0, team="unknown")
        with self.assertRaisesRegex(ValueError, "unavailable"):
            get("economics/tracker", {"scene": "recovery", "elapsed": 480})
        self.assertIn(
            "no next snapshot", query("Shift close", "economics:recovery")["answer"]
        )

    def test_network_preserves_identity_predecessors_and_receipts(self):
        def details(scene, key="A13-0141"):
            return get("economics/job", dict(scene=scene, key=key))

        record = details("busy")
        self.assertEqual(record["node"]["state"], "Blocked")
        self.assertEqual(record["node"]["line_number"], "0013")
        self.assertIn({"part": "SIM-IMPACT", "received": False}, record["parts"])
        self.assertIn("A13-0142", [x["job"] for x in record["successors"]])
        self.assertIn("A13-0140", [x["job"] for x in record["predecessors"]])
        answer = query("What is blocking A13-0141?", "economics:busy")
        self.assertEqual(answer["jobs"], ["A13-0141", "A13-0140", "A13-0142"])
        self.assertIn("SIM-PART", answer["answer"])
        external = details("busy", "A03-0181")
        self.assertIn("A28-0000", [x["job"] for x in external["predecessors"]])
        self.assertIn(
            {"part": "SIM-IMPACT", "received": True}, details("removal")["parts"]
        )
        self.assertIsNone(details("quiet")["node"]["line_number"])
        for q in ({}, {"key": "A30-0001"}, {"key": "A13-0141", "extra": True}):
            with self.assertRaises(ValueError):
                get("economics/job", q)

    def test_forecast_and_frozen_dispatch(self):
        params = dict(scene="busy")
        s = get("economics", params)
        frozen = get("economics/dispatch", params)
        self.assertEqual(frozen["id"], s["plan_id"])
        self.assertEqual(len(frozen["appointments"]), s["appointments"])
        self.assertEqual(len(frozen["assignments"]), s["next_shift"])
        self.assertIn(frozen["id"].encode(), get("economics/board", params))
        assigned = []
        offset = 0
        while offset is not None:
            page = get(
                "economics/forecast",
                dict(params, status="Committed", offset=str(offset)),
            )
            assigned.extend(page["items"])
            self.assertEqual(page["plan_id"], frozen["id"])
            self.assertEqual(page["forecast_revision"], s["forecast_revision"])
            self.assertLessEqual(len(page["items"]), 50)
            offset = page["next_offset"]

        def identity(items):
            return sorted(
                (
                    x["job"],
                    x["soi"],
                    x["line_number"],
                    x["start"],
                    tuple(x["crew"]),
                    tuple(x["bemsids"]),
                )
                for x in items
            )

        self.assertEqual(identity(assigned), identity(frozen["assignments"]))
        self.assertTrue(
            all(
                [seat["bemsid"] for seat in x["preference"]["seats"]] == x["bemsids"]
                for x in assigned
            )
        )
        for job in assigned:
            choice = job["preference"]
            if choice["verified_alternative"]:
                self.assertGreaterEqual(
                    choice["slack_minutes"], choice["training_minutes"]
                )
        later = get("economics/forecast", dict(params, status="Forecast"))
        self.assertTrue(all(x["preference"] is None for x in later["items"]))
        self.assertTrue(
            all(x["status"] == "Forecast" and not x["bemsids"] for x in later["items"])
        )
        for term in ("SIM-IMPACT", "SIM-PART"):
            (impact,) = get("economics/forecast", dict(params, q=term))["items"]
            self.assertEqual(impact["line_number"], "0013")
            self.assertEqual(impact["material"], s["impact"])
            self.assertEqual(impact["status"], "Blocked")
        missing = get("economics/forecast", dict(params, status="Blocked"))
        self.assertEqual(missing["total"], sum(s["blocked"].values()))
        self.assertEqual(s["open"], later["total"] + missing["total"] + len(assigned))
        checks = get("economics/forecast", dict(params, q="CHECK-01"))
        self.assertEqual(
            {(a["aircraft"], a["line_number"]) for a in checks["items"]},
            {("A06", "0006"), ("A21", "0021")},
        )

    def test_replay_responses_are_detached(self):
        x = get("economics", dict(scene="late"))
        x["crew"]["critical"].clear()
        x["aircraft"][0]["curve"][0] = (0, -20)
        x["impact"]["history"].clear()
        current = get("economics", dict(scene="late"))
        self.assertTrue(current["crew"]["critical"])
        self.assertGreaterEqual(current["aircraft"][0]["curve"][0][1], 0)
        self.assertEqual(len(current["impact"]["history"]), 1)
        params = dict(scene="busy", status="Blocked", q="A13-0141")
        page = get("economics/forecast", params)
        page["items"][0]["reason"] = "cleared"
        self.assertEqual(
            get("economics/forecast", params)["items"][0]["reason"], "parts"
        )

    def test_filters_and_context(self):
        for endpoint, values in [
            ("economics", dict(scene="unknown")),
            ("economics", dict(shift="night")),
            ("economics/dispatch", dict(elapsed="15")),
            ("economics/forecast", dict(offset="-1")),
            ("economics/forecast", dict(offset=True)),
            ("economics/forecast", dict(aircraft="A29", scene="quiet")),
            ("economics/forecast", dict(status="estimate")),
        ]:
            with self.subTest(values=values), self.assertRaises(ValueError):
                get(endpoint, values)
        self.assertIsNone(query("Explain the fleet", ""))
        x = query("Fleet replay late A26", "")
        self.assertIn("unconfirmed", x["answer"])
        self.assertEqual(x["plan_id"], get("economics", dict(scene="late"))["plan_id"])
        self.assertIn(
            "Fleet cost is unknown", query("Compare costs", x["context"])["answer"]
        )
        self.assertIn("A13-0141", query("fleet replay busy A13-0141", "")["answer"])
        self.assertEqual(
            query("How late is A13?", "economics:busy")["context"],
            "economics:busy",
        )
        self.assertIn(
            "before its scheduled 744", query("Fleet economics quiet A28", "")["answer"]
        )

    def test_invalid_archives(self):
        model = replay()
        row = model.row("busy")
        with TemporaryDirectory() as tmp:
            damaged = copy(model)
            damaged.home = Path(tmp)
            for key in FILES:
                with self.subTest(file=key):
                    with self.assertRaises(ValueError):
                        check_artifact(row, key, model.artifact("late", key))
                    (damaged.home / "busy.zip").write_bytes(b"broken")
                    with self.assertRaises(ArtifactError):
                        damaged.artifact("busy", key)
