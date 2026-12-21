"""Reported disruption is never a plan edit or synthetic production output."""

from contextlib import ExitStack
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo

import fleet_claims as review
from fleet_results import performance
from fleet_source import CAL, ZONE, SCENES
from model import Job, Edge
from shift_calendar import credit
from shift_cycle import Assignment, Completion, Cut, Frozen, compare
from worklog import Conflict


class Shifts:
    selected = "test"
    run_info = {"implementation": "0" * 64}

    def __init__(self, *, unresolved=False, early=False):
        self.plans = {}
        self.rows = {}
        self.graph = SimpleNamespace(
            jobs={
                "J": Job("A", team="work", parents=(Edge("P"),)),
                "P": Job("A", team="qa"),
                "M": Job("B", team="qa"),
                "DOWN": Job("A", team="work", parents=(Edge("J"),)),
                "F": Job("A", team="work"),
            },
            completed={"OLD": (10, 20)},
            is_operation=lambda _: True,
        )
        previous = None
        for index, scene in enumerate(SCENES):
            start = CAL.first + 480 * index
            opened = [("J", "A"), ("P", "A"), ("M", "B"), ("DOWN", "A"), ("F", "A")]
            done = []
            if index >= 2:
                opened.remove(("F", "A"))
                done.append(Completion("F", "A", CAL.first + 500, CAL.first + 501))
                if unresolved:
                    opened.remove(("J", "A"))
                if early:
                    opened.remove(("M", "B"))
                    done.append(Completion("M", "B", CAL.first + 500, CAL.first + 501))
            cut = Cut(start, tuple(opened), tuple(done))

            def book(key, tm, shift, duration, crew):
                return Assignment(
                    key,
                    self.graph.jobs[key].aircraft,
                    tm,
                    crew,
                    start + shift,
                    start + shift + duration,
                    key == "J",
                )

            duties = [
                book("F", "work", 0, 20, ("w",)),
                book("J", "work", 90, 40, ("w", "b")),
                book("P", "qa", 0, 30, ("q",)),
                book("M", "qa", 35, 20, ("q",)),
            ]
            frozen = Frozen(
                cut,
                start + 480,
                tuple(a for a in duties if a.job in dict(opened)),
                "parts",
            )
            self.plans[scene] = frozen
            date = datetime.fromtimestamp(start * 60, ZoneInfo(ZONE))
            self.rows[scene] = dict(
                scene=scene,
                cutoff=date.isoformat(),
                plan_id=frozen.id,
                credit=credit(date, ZONE),
                closure=compare(previous, cut) if previous else None,
            )
            previous = frozen

    def row(self, scene):
        return self.rows[scene]

    def identity(self, scene):
        r = self.rows[scene]
        return dict(
            scene=scene,
            cutoff=r["cutoff"],
            plan_id=r["plan_id"],
            synthetic=True,
            revision="d" * 64,
            **r["credit"],
        )


ME, IE = review.ROUTES["missing"]


def event(action, by, key=1):
    return dict(id=key, action=action, by=by, note="Synthetic supporting observation")


class Claims(unittest.TestCase):
    def setUp(self):
        context = ExitStack()
        self.addCleanup(context.close)
        self.model = Shifts()
        for module in ("fleet_claims", "fleet_results"):
            context.enter_context(
                patch(module + ".opening", side_effect=lambda m, s: m.plans[s])
            )
        context.enter_context(
            patch(
                "fleet_claims.context",
                side_effect=lambda m, s: SimpleNamespace(case=m.graph),
            )
        )
        context.enter_context(patch("forward_release.replay", return_value=self.model))
        self.events = []

    def report(self, **changes):
        return (
            dict(
                action="report",
                by="Assigned mechanic",
                note="Release missing at start",
                opening="quiet",
                plan=self.model.row("quiet")["plan_id"],
                job="J",
                cause="missing",
                reference="M",
            )
            | changes
        )

    def request(self, at="busy", **changes):
        return (
            dict(timeline="outlook", scene=at, plan_id=self.model.row(at)["plan_id"])
            | changes
        )

    def read(self, at="busy", **changes):
        return review.evaluate(
            self.model, self.request(at, **changes), self.events, hosted=True
        )

    def post(self, data, at="busy"):
        reply = self.read(at, event=data, version=len(self.events))
        self.events.append(reply["appended"])
        return reply

    def approve(self, at="busy"):
        self.post(self.report(), at)
        self.post(event("confirm", ME), at)
        self.post(event("confirm", IE), at)
        return self.post(event("approve", review.INDEPENDENT), at)

    def test_missing_precedence_two_desks_owner_credit_and_reversal(self):
        before = deepcopy(self.model.plans)
        report = self.post(self.report(), "quiet")
        self.assertFalse(report["closed"])
        case = report["cases"][0]
        self.assertEqual(case["affected"]["team"], "work")
        self.assertEqual(
            case["source"],
            dict(
                team="qa", aircraft="B", mbu="Inspection", superintendent="Position 3"
            ),
        )
        self.assertEqual(
            case["routed_to"], ["Manufacturing engineering", "Industrial engineering"]
        )
        self.post(event("acknowledge", review.OWNER), "quiet")
        self.post(event("confirm", IE), "quiet")
        with self.assertRaises(ValueError):
            self.post(event("approve", review.INDEPENDENT))
        with self.assertRaises(ValueError):
            self.post(event("confirm", IE), "quiet")
        self.post(event("confirm", ME), "quiet")
        with self.assertRaisesRegex(ValueError, "adjacent"):
            self.post(event("approve", review.INDEPENDENT), "quiet")
        with self.assertRaises(ValueError):
            self.post(event("approve", ME))
        after = self.post(event("approve", review.INDEPENDENT))
        self.assertEqual(after["cases"][0]["relieved"], 80)
        prior = self.read("quiet", opening="quiet")
        self.assertEqual(prior["cases"][0]["status"], "No relief")
        self.assertIsNone(prior["score"])
        with self.assertRaises(Conflict):
            self.post(event("reverse", review.INDEPENDENT), "quiet")
        scoped = self.read(level="team", unit="work")["score"]
        self.assertEqual(scoped["raw"]["score"], 20.0)
        self.assertEqual(scoped["adjusted"]["score"], 100.0)
        self.assertEqual(scoped["adjusted"]["P"], 20)
        self.assertEqual(
            self.read(level="team", unit="qa")["score"]["adjusted"]["E"], 0
        )
        self.assertEqual(self.read(level="team", unit="qa")["cases"], [])
        revised = self.post(event("reverse", review.INDEPENDENT), "late")
        self.assertEqual(revised["cases"][0]["status"], "Reversed")
        self.assertEqual(
            self.read("late", opening="quiet")["score"]["adjusted"]["E"], 0
        )
        self.assertEqual(self.read()["score"]["adjusted"]["E"], 80)
        self.assertEqual(self.model.plans, before)
        self.assertEqual(self.model.graph.jobs["J"].parents, (Edge("P"),))

    def test_scope_pooling_no_credit_for_partial_period_or_unknown_evidence(self):
        self.approve()
        filters = dict(period="day", date="2031-01-02", group="superintendent")
        partial = self.read(performance=filters)
        self.assertIsNone(partial["adjusted"]["score"])
        full = self.read("removal", performance=filters)
        self.assertEqual(
            full["raw"], performance(self.model, "removal", **filters)["results"]
        )
        self.assertEqual(full["adjusted"]["summary"]["E"], 80)
        # Frozen crew-minutes are 150 overnight, then 130 and 130.
        self.assertEqual(full["raw"]["summary"]["B"], 410)
        self.assertEqual(full["raw"]["summary"]["P"], 20)
        self.assertEqual(full["raw"]["score"], 4.9)
        self.assertEqual(full["adjusted"]["score"], round(100 * 20 / (410 - 80), 1))
        self.assertEqual([r["E"] for r in full["adjusted"]["groups"]], [0, 0, 80])
        self.assertEqual(full["adjusted"]["summary"]["B"], full["raw"]["summary"]["B"])
        range_query = dict(
            period="range",
            start="2031-01-02",
            end="2031-01-02",
            duty="3",
            level="mbu",
            unit="Assembly",
        )
        closed = self.read(performance=range_query)["adjusted"]
        self.assertEqual(closed["score"], 100)
        self.assertEqual(
            self.read(performance=range_query | dict(unit="Inspection"))["adjusted"][
                "summary"
            ]["E"],
            0,
        )
        with self.assertRaises(ValueError):
            self.read(performance=dict(relief="120"))
        with self.assertRaises(ValueError):
            self.read(performance={}, event=self.report(), version=4)
        with self.assertRaises(ValueError):
            self.read(performance=dict(opening="busy"))

    def test_ineligible_and_unresolved_evidence_stay_open_for_engineering(self):
        for source, job, reason in (
            ("UNKNOWN", "J", "No matching"),
            ("OLD", "J", "complete before"),
            ("DOWN", "J", "cycle"),
            ("M", "F", "Completed"),
        ):
            self.events.clear()
            self.post(self.report(reference=source, job=job))
            self.post(event("confirm", ME))
            self.post(event("confirm", IE))
            self.assertIn(reason, self.read()["cases"][0]["reason"])
            with self.assertRaisesRegex(ValueError, reason):
                self.post(event("approve", review.INDEPENDENT))
        self.events.clear()
        self.model = Shifts(early=True)
        with self.assertRaisesRegex(ValueError, "cleared"):
            self.approve()
        self.events.clear()
        self.model = Shifts(unresolved=True)
        with self.assertRaisesRegex(ValueError, "unresolved"):
            self.approve()
        self.assertIsNone(self.read()["score"]["adjusted"]["score"])

    def test_delay_discovery_only_when_supported_and_existing_edges_are_distinct(self):
        item = next(t for t in self.read()["duties"] if t["job"] == "J")
        self.assertEqual(item["delayed"], [{"job": "P", "team": "qa"}])
        self.assertFalse(any(t["delayed"] for t in self.read(opening="busy")["duties"]))
        for change in [
            dict(reference="P"),
            dict(cause="delay"),
            dict(reference="J"),
            dict(job="X"),
            dict(plan="wrong"),
            dict(opening="late"),
            dict(minutes=120),
            dict(note=""),
            dict(source={"team": "other"}),
        ]:
            with self.assertRaises(ValueError):
                self.post(self.report(**change))
        self.post(self.report(reference="P", cause="delay"))
        with self.assertRaisesRegex(ValueError, "Already reported"):
            self.post(self.report(reference="P", cause="delay"))
        self.post(event("decline", ME))
        self.post(event("confirm", IE))
        self.assertEqual(self.read()["cases"][0]["status"], "Declined")
        with self.assertRaises(ValueError):
            self.post(event("approve", review.INDEPENDENT))

    def test_overlap_denial_and_no_points_when_entire_denominator_is_excused(self):
        self.approve()
        self.post(self.report(cause="tool", reference="FIX"))
        self.post(event("confirm", "Tool support", 5))
        with self.assertRaisesRegex(ValueError, "already has"):
            self.post(event("approve", review.INDEPENDENT, 5))
        self.post(event("reverse", review.INDEPENDENT))
        self.post(event("deny", review.INDEPENDENT, 5))
        with self.assertRaises(ValueError):
            self.post(event("approve", review.INDEPENDENT, 5))
        for job in ["M", "P"]:
            key = len(self.events) + 1
            self.post(self.report(job=job, cause="material", reference="SIM-PART"))
            self.post(event("confirm", "Supply chain", key))
            self.post(event("approve", review.INDEPENDENT, key))
        score = self.read(level="team", unit="qa")["score"]
        self.assertIsNone(score["adjusted"]["score"])
        self.assertEqual(score["raw"]["score"], 0)

    def test_tab_and_local_journals_are_distinct_and_conflicts_cannot_write(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "review.sqlite"
            request = self.request(event=self.report(), version=0)
            first = review.serve(request, path)
            with self.assertRaises(Conflict):
                review.serve(request, path)
            with self.assertRaises(Conflict):
                review.serve(self.request(plan_id="wrong"), path)
            with self.assertRaises(ValueError):
                review.serve(self.request(journal=[]), path)
            self.assertEqual(
                review.serve(self.request(), path)["cases"], first["cases"]
            )
            self.assertFalse(review.serve(self.request())["cases"])
            self.assertFalse(review.serve(self.request("quiet"), path)["cases"])
            trial = review.serve(request)
            self.assertEqual(trial["storage"], "tab")
            self.assertEqual(
                review.serve(self.request(journal=[trial["appended"]]))["cases"],
                trial["cases"],
            )
            for invalid in (
                None,
                {"at": "bad"},
                [{}],
                [trial["appended"]] * 49,
                [trial["appended"], self.report() | dict(at="quiet")],
            ):
                with self.assertRaises(ValueError):
                    review.serve(self.request(journal=invalid))
