"""Cross-cutoff, integrity and operational semantics of the read-only command view."""

from copy import deepcopy
from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch

import decision_data as study
from decision_service import PANELS, get, movement, trend
from etrac import minute
from fleet_follow import tracker
from fleet_results import performance
from fleet_source import SCENES
from forward_release import replay, get as api
from interventions import Signal, Policy, group, prioritize, visible_signals


class TestDecisions(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = replay()

    def test_distribution_uses_joint_paths_exact_cdf_and_requires_complete_mass(self):
        values = [(100, 32), (180, 18), (450, 40), (900, 10)]
        self.assertEqual(
            study.distribution(values, 110, 170),
            dict(p50=180, p90=450, hold_pct=32, on_time_pct=32),
        )
        self.assertEqual(study.quantile(values, 91), 900)
        self.assertIsNone(study.distribution(values, 100)["on_time_pct"])
        self.assertIsNone(study.quantile([(None, 1), (2, 99)], 50))
        with self.assertRaises(ValueError):
            study.quantile([(1, 98)], 50)
        with self.assertRaises(ValueError):
            study.quantile([(1, -10), (2, 110)], 90)
        for weight in (True, 0, 30.0):
            with self.assertRaises(ValueError):
                study.path_check(
                    [
                        dict(name="a", verified=True, weight=weight),
                        dict(name="b", verified=True, weight=100 - weight),
                    ]
                )
        # Each aircraft can look on time at P90. In every late path at
        # least one plane slips, so the P90 of the joint cost is still 500.
        paths = []
        for name, w, one, two in (("plan", 80, 0, 0), ("a", 10, 5, 0), ("b", 10, 0, 5)):
            paths.append(
                dict(
                    name=name,
                    kind="path",
                    label=name,
                    verified=True,
                    weight=w,
                    gates={},
                    changes=[],
                    exchanges=0,
                    finishes={"a": one, "b": two},
                    prices={"a": 100 * one, "b": 100 * two},
                    cost={
                        "fleet_delta": 100 * (one + two),
                        "forecast_total": 100 * (one + two),
                    },
                )
            )
        before = dict(a=0, b=0)
        risk = study.exposure(
            dict(trials=paths, price=before, target=before, finish=before), {"a", "b"}
        )
        self.assertEqual([r["p90_slip"] for r in risk["aircraft"]], [0, 0])
        self.assertEqual(risk["fleet"]["cost"]["p90"], 500)
        self.assertEqual(risk["fleet"]["all_hold_pct"], 80)
        paths[0]["verified"] = False
        with self.assertRaises(ValueError):
            study.exposure(
                dict(trials=paths, price=before, target=before, finish=before), {"a"}
            )

    def test_known_cutoff_replays_no_leakage_or_false_precision(self):
        for scene in SCENES:
            out = get(self.m, scene)
            self.assertTrue(out["study"]["available"], scene)
            self.assertEqual(out["plan_id"], self.m.identity(scene)["plan_id"])
            now = self.m.row(scene)
            self.assertEqual(out["selection"]["open"], now["placed"])
            self.assertEqual(out["selection"]["commitments"], now["next_shift"])
            self.assertEqual(
                sum(out["selection"]["counts"].values()), now["next_shift"]
            )
            self.assertEqual(out["fleet"]["history"][-1]["total"], now["penalty"])
            self.assertEqual(out["runtime"]["board_s"], now["board_s"])
            self.assertEqual(out["runtime"]["forecast_s"], now["forecast_s"])
            self.assertEqual(
                sum(row["weight"] for row in out["risk"]["fleet"]["paths"]), 100
            )
            self.assertEqual(
                [t["scene"] for t in out["scores"]], list(SCENES[: SCENES.index(scene)])
            )
            if out["scores"]:
                self.assertEqual(
                    out["scores"][-1]["score"],
                    performance(self.m, scene)["results"]["score"],
                )
        gap = get(self.m, "late", panel="risk")
        self.assertEqual(gap["fleet"]["history"][-1]["unknown"], ["A26"])
        self.assertIsNone(gap["risk"]["fleet"]["cost"]["p90"])
        self.assertIsNone(gap["risk"]["fleet"]["cost"]["hold_pct"])
        self.assertIsNone(
            next(x for x in gap["risk"]["aircraft"] if x["aircraft"] == "A26")["price"]
        )
        missing = get(self.m, "late", panel="impact")
        self.assertTrue(all(x["delta"] is None for x in missing["page"]["items"]))
        self.assertFalse(get(self.m, "late")["biggest"])
        self.assertIsNone(trend(self.m, "busy")["difference"])
        self.assertTrue(trend(self.m, "busy")["added"])
        self.assertIsNotNone(trend(self.m, "quiet")["difference"])
        self.assertFalse(movement(self.m, "initial", {"A14"}))

    def test_close_and_role_lens_are_independent_of_economics(self):
        now = get(self.m, "busy", elapsed="465")
        self.assertFalse(now["closed"])
        self.assertEqual(now["selection"]["commitments"], 390)
        self.assertEqual(now["selection"]["counts"]["act"], 1)
        self.assertEqual(now["selection"]["counts"]["done"], 0)
        self.assertEqual(now["scores"][-1]["scene"], "quiet")
        close = get(self.m, "busy", elapsed=480)
        self.assertTrue(close["closed"])
        self.assertEqual(close["selection"]["counts"]["handoff"], 382)
        self.assertEqual(close["selection"]["counts"]["done"], 8)
        self.assertEqual(
            close["scores"][-1]["score"], tracker(self.m, "busy", 480)["score"]
        )
        for key in ("fleet", "plan_id", "forecast_revision", "risk", "runtime"):
            self.assertEqual(now[key], close[key], key)
        views = [
            get(self.m, "busy", level="team", unit=name) for name in ("work", "qa")
        ]
        self.assertEqual(sum(x["selection"]["commitments"] for x in views), 390)
        self.assertEqual(sum(x["selection"]["open"] for x in views), 50000)
        self.assertTrue(all(x["fleet"] == now["fleet"] for x in views))
        self.assertEqual(
            views[1]["selection"],
            get(self.m, "busy", level="mbu", unit="Inspection")["selection"],
        )
        self.assertFalse(
            get(self.m, "busy", level="superintendent", unit="Position 1")["scores"]
        )
        self.assertEqual(
            get(self.m, "busy", level="superintendent", unit="Position 1", elapsed=480)[
                "scores"
            ][-1]["scene"],
            "busy",
        )
        night = get(self.m, "quiet")
        self.assertIn("2031-01-01T22:00", night["cutoff"])
        self.assertEqual(night["credit_date"], "2031-01-02")
        self.assertEqual(night["fleet"]["history"][-1]["aircraft"], 28)

    def test_scenario_coverage_scoped_pages_and_material_dates(self):
        def all_rows(**kwargs):
            offset = 0
            rows = []
            while offset is not None:
                x = api(
                    "outlook/decisions",
                    dict(scene="busy", offset=str(offset), **kwargs),
                )
                page = x["page"]
                rows.extend(page["items"])
                offset = page["next_offset"]
            self.assertEqual(len(rows), page["count"])
            return rows

        cases = all_rows(panel="impact")
        self.assertEqual(len(cases), len({x["case"] for x in cases}))
        self.assertEqual(sum(x["kind"] == "handoff" for x in cases), 160)
        self.assertEqual(
            sum(x["kind"] == "handoff" and x["delta"] > 0 for x in cases), 7
        )
        self.assertTrue(
            all(
                x["verified"]
                and x["delta"] == sum(c["delta"] for c in x["differences"])
                for x in cases
            )
        )
        supply = all_rows(panel="impact", q="sim-valve", filter="supplier")
        self.assertEqual(len(supply), 1)
        row = supply[0]
        self.assertEqual(row["delta"], 81600)
        self.assertEqual(row["material"]["used"], "2031-01-23T11:00+00:00")
        self.assertEqual(row["material"]["ecd"], "2031-02-12")
        self.assertEqual(row["key"], "A29-0141")
        self.assertTrue(row["material"]["capped"])
        self.assertEqual(row["material"]["line"], "0029")
        self.assertEqual([r["delta"] for r in cases if r["kind"] == "expedite"], [0, 0])
        self.assertFalse(
            all_rows(panel="impact", level="team", unit="qa", q="SIM-LONG")
        )
        actions = all_rows(panel="interventions")
        self.assertEqual(len({x["job"] for x in actions}), 390)
        self.assertEqual(
            {x["job"] for x in actions},
            {x["job"] for x in tracker(self.m, "busy")["items"]},
        )
        self.assertTrue(
            all(
                x["team"] == "qa"
                for x in all_rows(panel="interventions", level="team", unit="qa")
            )
        )
        self.assertEqual(
            all_rows(panel="interventions", q="SIM-P401")[0]["job"], "A00-0180"
        )
        self.assertEqual(len(all_rows(panel="interventions", filter="act")), 5)
        self.assertEqual(len(all_rows(panel="interventions", filter="watch")), 2)

    def test_no_substitution_for_missing_or_modified_evidence(self):
        raw = deepcopy(study.read(self.m, "busy"))
        raw["trials"][-1]["prices"]["A00"] += 1
        with self.assertRaisesRegex(ValueError, "price"):
            study.validate(raw, self.m, "busy")
        with self.assertRaisesRegex(ValueError, "Different"):
            study.validate(raw, self.m, "late")
        with (
            patch.dict(study.DIGESTS, busy="0" * 64),
            self.assertLogs("decision_service"),
        ):
            for panel in PANELS:
                view = get(self.m, "busy", panel=panel)
                self.assertFalse(view["study"]["available"])
                self.assertIsNone(view["selection"]["open"])
                self.assertTrue(view["selection"]["counts"]["act"])
                if panel == "impact":
                    self.assertIsNone(view["page"])
                elif panel != "interventions":
                    self.assertIsNone(view["risk"])
        self.assertTrue(get(self.m, "busy")["study"]["available"])

    def test_reject_malformed_queries_and_unknown_organizations(self):
        for params in (
            dict(panel="write"),
            dict(level="team", unit="other"),
            dict(panel="risk", q="x"),
            dict(scene="unknown"),
            dict(elapsed=2.1),
            dict(elapsed=-1),
            dict(elapsed=True),
            dict(panel="impact", filter="act"),
            dict(attack="1"),
            dict(offset=-1),
            dict(panel="interventions", q="x" * 81),
            dict(panel="impact", offset=50000),
            dict(scene="recovery", elapsed=480),
            dict(level="superintendent", unit="Position 9"),
            dict(panel="impact", aircraft="invalid"),
        ):
            with self.subTest(params=params), self.assertRaises(ValueError):
                api("outlook/decisions", params)


class TestSignals(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger = tracker(replay(), "busy", 360)
        cls.at = minute(cls.ledger["asof"])

    def test_observation_watermarks_late_correction_and_no_completion_inference(self):
        k = self.ledger["items"][0]["job"]
        t = self.at
        e = Signal(k, "tool", t - 30, t - 20)
        clear = Signal(k, "clear", t - 10, t + 5)
        self.assertEqual(visible_signals([clear, e], t), {k: e})
        self.assertEqual(visible_signals([clear, e], t + 5), {k: clear})
        self.assertFalse(visible_signals([replace(e, effective=t + 1)], t))
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            visible_signals([e, replace(e, kind="crew")], t)
        with self.assertRaises(ValueError):
            Policy(0, 75)
        original = deepcopy(self.ledger)

        def view(signal):
            rows = prioritize(self.ledger, ["work", "qa"], [], events=signal)
            return next(x for x in rows if x["job"] == k)

        self.assertEqual(view([e, clear])["tier"], "act")
        self.assertEqual(view([replace(clear, recorded=t)])["tier"], "check")
        self.assertEqual(view([replace(e, kind="posting")])["tier"], "check")
        self.assertEqual(
            view([replace(e, effective=t - 95)])["cause"], "Stale support report"
        )
        network = view([replace(e, kind="missing")])
        self.assertEqual(network["report_cause"], "missing")
        for kind in ("material", "inspection", "tool"):
            self.assertEqual(view([replace(e, kind=kind)])["report_cause"], kind)
        for obs in (replace(e, effective=t - 95), clear, replace(e, kind="crew")):
            self.assertIsNone(view([obs])["report_cause"])
        self.assertIn("Manufacturing engineering", network["owner"])
        self.assertIn("Industrial engineering", network["owner"])
        self.assertIn("Fulfillment", view([replace(e, kind="material")])["owner"])
        self.assertEqual(self.ledger, original)

    def test_no_report_does_not_mean_a_mechanic_failed(self):
        base = prioritize(self.ledger, ["work", "qa"], [], events=[])
        totals = group(base)["counts"]
        self.assertEqual(totals["check"], 367)
        self.assertEqual(totals["act"] + totals["watch"] + totals["handoff"], 0)
        self.assertTrue(any(r["cause"] == "Predecessor unconfirmed" for r in base))
        self.assertFalse(any(r["delta"] is not None for r in base))
        self.assertTrue(all(r["respond_by"] is None for r in base))
        with self.assertRaises(ValueError):
            prioritize(
                self.ledger,
                ["work"],
                [],
                events=[Signal("outside", "crew", self.at, self.at)],
            )
