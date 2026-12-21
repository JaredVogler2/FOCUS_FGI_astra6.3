"""Reported disruption is never a plan edit or synthetic production output."""

from contextlib import ExitStack
from copy import deepcopy
from dataclasses import replace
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
from model import Job, Edge, Rule
from fleet_cases import shared
from forward_solver import schedule
from verify import verify
from shift_calendar import credit
from shift_cycle import Assignment, Completion, Cut, Frozen, compare
from worklog import Conflict


class Shifts:
    selected = "test"
    run_info = {"implementation": "0" * 64}

    def __init__(self, *, unresolved=False, early=False, during=False):
        self.plans = {}
        self.rows = {}
        self.graph = SimpleNamespace(
            jobs={
                "J": Job("A", team="work", parents=(Edge("P"),)),
                "P": Job("B", team="qa"),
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
            opened = [("J", "A"), ("P", "B"), ("M", "B"), ("DOWN", "A"), ("F", "A")]
            done = []
            if index >= 2:
                opened.remove(("F", "A"))
                done.append(Completion("F", "A", CAL.first + 500, CAL.first + 501))
                if unresolved:
                    opened.remove(("J", "A"))
                if early or during:
                    opened.remove(("P", "B"))
                    end = CAL.first + (590 if during else 501)
                    done.append(Completion("P", "B", end - 1, end))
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
                    bemsids=tuple("SIM-" + v for v in crew),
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
        self.post(self.report(cause="delay", reference="P"), at)
        self.post(event("confirm", ME) | dict(release="withheld"), at)
        self.post(event("confirm", IE) | dict(release="withheld"), at)
        return self.post(event("approve", review.INDEPENDENT), at)

    def test_recorded_predecessor_two_desks_owner_credit_and_reversal(self):
        before = deepcopy(self.model.plans)
        report = self.post(self.report(cause="delay", reference="P"), "quiet")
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
        self.post(event("confirm", IE) | dict(release="withheld"), "quiet")
        with self.assertRaises(ValueError):
            self.post(event("approve", review.INDEPENDENT))
        with self.assertRaises(ValueError):
            self.post(event("confirm", IE), "quiet")
        self.post(event("confirm", ME) | dict(release="withheld"), "quiet")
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

    def test_open_shift_roster_does_not_load_a_graph_for_future_signals(self):
        with patch(
            "fleet_claims.context", side_effect=AssertionError("unexpected graph")
        ):
            info = self.read("busy", opening="busy")
        self.assertFalse(info["closed"])
        self.assertIsNone(info["miss_census"])
        self.assertTrue(info["duties"])
        self.assertTrue(all(not d["delayed"] for d in info["duties"]))

    def test_handoff_counts_a_missed_assignment_once_per_opening(self):
        self.assertIsNone(self.read("initial", performance={})["handoff"])
        day = dict(period="day", date="2031-01-02")
        self.post(self.report())
        self.post(self.report(cause="material", reference="KIT"))
        self.post(self.report(job="F", cause="search", reference="KIT"))
        partial = self.read(performance=day)
        self.assertFalse(partial["raw"]["coverage"]["complete"])
        self.assertEqual(partial["handoff"]["missed"], 3)
        self.assertEqual(partial["handoff"]["reported"], 1)
        result = self.read("removal", performance=day)
        handoff = result["handoff"]
        self.assertEqual(
            [s["scene"] for s in handoff["shifts"]], ["quiet", "busy", "late"]
        )
        self.assertEqual([s["shift_number"] for s in handoff["shifts"]], [3, 1, 2])
        self.assertEqual([s["reported"] for s in handoff["shifts"]], [1, 0, 0])
        self.assertEqual(handoff["missed"], 9)
        self.assertEqual(handoff["reported"], 1)
        self.assertEqual(handoff["automatic_only"], 8)
        self.assertEqual(handoff["automatic_only_minutes"], 310)
        self.assertEqual(handoff["unresolved"], 0)
        self.assertEqual(result["raw"], result["adjusted"])
        for options, counts in [
            (dict(level="team", unit="work"), (3, 1, 2, 160)),
            (dict(level="mbu", unit="Inspection"), (6, 0, 6, 150)),
            (dict(level="superintendent", unit="Position 3"), (3, 1, 2, 50)),
            (dict(duty="3"), (3, 1, 2, 50)),
            (dict(duty="2"), (3, 0, 3, 130)),
            (dict(date="2031-03-12"), (0, 0, 0, 0)),
        ]:
            with self.subTest(options=options):
                h = self.read("removal", performance=day | options)["handoff"]
                self.assertEqual(
                    (
                        h["missed"],
                        h["reported"],
                        h["automatic_only"],
                        h["automatic_only_minutes"],
                    ),
                    counts,
                )

    def test_handoff_excludes_unknown_outcomes_and_future_reports(self):
        self.model = Shifts(unresolved=True)
        self.post(self.report())
        self.post(
            self.report(job="P", cause="search", reference="", by="Manager"),
            "late",
        )
        q = dict(period="shift", opening="quiet")
        earlier = self.read(performance=q)["handoff"]
        later = self.read("late", performance=q)["handoff"]
        self.assertEqual(
            (earlier["missed"], earlier["unresolved"], earlier["reported"]), (2, 1, 0)
        )
        self.assertEqual(
            (later["missed"], later["unresolved"], later["reported"]), (2, 1, 1)
        )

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
        self.model = Shifts(during=True)
        with self.assertRaisesRegex(ValueError, "during"):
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
            dict(note=" " * 240 + "a"),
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
            self.post(self.report(job=job, cause="inspection", reference="SIM-INSPECT"))
            self.post(event("confirm", "Quality", key))
            self.post(event("approve", review.INDEPENDENT, key))
        score = self.read(level="team", unit="qa")["score"]
        self.assertIsNone(score["adjusted"]["score"])
        self.assertEqual(score["raw"]["score"], 0)

    def test_unexcused_reports_survive_both_reviews_and_cannot_change_scores(self):
        for cause, owners in (
            ("missing", [ME, IE]),
            ("material", ["Fulfillment"]),
            ("search", ["Fulfillment"]),
            ("other", ["Shift lead"]),
        ):
            with self.subTest(cause=cause):
                self.events.clear()
                current = self.post(self.report(cause=cause), "quiet")
                self.assertEqual(current["cases"][0]["routed_to"], owners)
                for by in owners:
                    self.post(event("confirm", by))
                item = self.read()["cases"][0]
                self.assertEqual(item["status"], "Feedback only")
                self.assertIn(review.FEEDBACK_ONLY[cause], item["reason"])
                self.assertEqual(item["relieved"], 0)
                with self.assertRaisesRegex(ValueError, "only"):
                    self.post(event("approve", review.INDEPENDENT))
                score = self.read()["score"]
                self.assertEqual(score["raw"], score["adjusted"])

    def test_partial_release_stays_in_log_and_unknown_is_ineligible(self):
        for evidence, me, ie in (
            ("partial", "withheld", "withheld"),
            ("unknown", "partial", "withheld"),
            ("unknown", "withheld", "unknown"),
            ("withheld", "withheld", None),
        ):
            with self.subTest(report=evidence, me=me, ie=ie):
                self.events.clear()
                before = deepcopy(self.model.plans)
                self.post(self.report(cause="delay", reference="P", release=evidence))
                self.post(event("confirm", ME) | dict(release=me))
                self.post(event("confirm", IE) | (dict(release=ie) if ie else {}))
                with self.assertRaises(ValueError):
                    self.post(event("approve", review.INDEPENDENT))
                case = self.read()["cases"][0]
                self.assertEqual(case["release"], evidence)
                self.assertEqual(case["status"], "No relief")
                self.assertEqual(case["checks"], {ME: me, IE: ie or "unknown"})
                self.assertEqual(self.model.graph.jobs["J"].parents, (Edge("P"),))
                self.assertEqual(self.model.plans, before)

    def test_every_miss_has_a_single_close_record_with_any_number_of_reports(self):
        self.assertIsNone(self.read("quiet", opening="quiet")["miss_census"])
        self.assertEqual(
            self.read()["miss_census"],
            dict(missed=3, both=0, signal=1, reported=0, needed=2, unresolved=0),
        )
        self.post(self.report(person="SIM-w", observed_minute=185), "quiet")
        self.post(
            self.report(cause="search", reference="KIT-1", by="Shift lead"), "quiet"
        )
        reply = self.post(
            self.report(cause="material", job="M", reference="KIT-2", by="Manager"),
            "quiet",
        )
        self.assertEqual(len(reply["cases"]), 3)
        self.assertEqual(reply["cases"][-1]["observed_at"], "2031-01-02T06:05+00:00")
        self.assertEqual(reply["cases"][-1]["credit_date"], "2031-01-02")
        close = self.read()
        self.assertEqual(
            close["miss_census"],
            dict(missed=3, both=1, signal=0, reported=1, needed=1, unresolved=0),
        )
        jobs = {x["job"]: x for x in close["duties"]}
        self.assertEqual(jobs["J"]["reports"], [2, 1])
        self.assertEqual(jobs["J"]["reason_status"], "both")
        self.assertNotIn("reason_status", jobs["F"])
        self.assertEqual(jobs["P"]["reason_status"], "needed")
        self.assertEqual(
            self.read(level="team", unit="work")["miss_census"]["missed"], 1
        )

    def test_partial_operation_report_never_moves_a_finish_start_link(self):
        self.post(self.report(cause="delay", reference="P", release="partial"))
        c = shared({"J": Rule(((0, 9),), "release"), "P": Rule(((0, 1),), "release")})
        c = replace(
            c,
            jobs=c.jobs
            | {"J": replace(c.jobs["J"], parents=self.model.graph.jobs["J"].parents)},
        )
        plan = schedule(c, "baseline").checked.forecast
        verify(c, plan)
        parent, child = sorted(plan.work, key=lambda x: x.start)
        self.assertEqual((parent.key, child.key), ("P", "J"))
        self.assertGreaterEqual(child.start, parent.start + c.jobs["P"].minutes)
        with self.assertRaisesRegex(ValueError, "edge"):
            verify(
                c,
                replace(
                    plan,
                    work=[
                        replace(child, start=parent.start),
                        replace(parent, start=child.start),
                    ],
                ),
            )

    def test_unknown_identity_does_not_prevent_reporting_or_create_false_owner(self):
        self.post(self.report(reference="", person="SIM-b"), "quiet")
        state = self.post(self.report(reference="", person="SIM-w"))
        self.assertEqual(len(state["cases"]), 2)
        self.assertIsNone(state["cases"][0]["source"])
        self.assertEqual(state["miss_census"]["both"], 1)
        item = next(x for x in state["duties"] if x["job"] == "J")
        self.assertEqual(item["capture"]["at"], self.model.row("busy")["cutoff"])
        with self.assertRaises(ValueError):
            self.post(self.report(reference="", cause="inspection"))

    def test_cannot_name_different_mechanic_or_invent_time_or_release(self):
        for change in [
            dict(person="SIM-q"),
            dict(person="SIM-w", by="Manager"),
            dict(observed_minute=480),
            dict(observed_minute=True),
            dict(observed_minute=-1),
            dict(release="available"),
            dict(cause="material", release="partial"),
        ]:
            with self.assertRaises(ValueError):
                self.post(self.report(**change))
        self.post(self.report())
        with self.assertRaises(ValueError):
            self.post(event("confirm", ME) | dict(release="withheld"))

    def test_independent_miss_audit_rejects_dropped_signals_and_invented_earnings(self):
        from check_reason_evidence import expected, check_ledger

        self.model = Shifts(unresolved=True)
        truth = expected(
            self.model.plans["quiet"].payload(),
            self.model.plans["busy"].payload(),
            self.model.graph.jobs,
        )
        cutoff = self.model.row("busy")["cutoff"]
        report = self.read()
        counts = check_ledger(report, truth, cutoff)
        self.assertEqual(counts["unresolved"], 1)
        self.assertIsNone(report["score"]["raw"]["P"])
        report["score"]["raw"]["P"] = 20
        with self.assertRaisesRegex(ValueError, "production"):
            check_ledger(report, truth, cutoff)

        self.model = Shifts()
        truth = expected(
            self.model.plans["quiet"].payload(),
            self.model.plans["busy"].payload(),
            self.model.graph.jobs,
        )
        report = self.read()
        self.assertEqual(check_ledger(report, truth, cutoff)["signals"], 1)
        j = next(x for x in report["duties"] if x["job"] == "J")
        j["delayed"].clear()
        with self.assertRaisesRegex(ValueError, "prerequisite"):
            check_ledger(report, truth, cutoff)
        report = self.read()
        next(x for x in report["duties"] if x["job"] == "J")["capture"]["at"] = "wrong"
        with self.assertRaisesRegex(ValueError, "automatic closing"):
            check_ledger(report, truth, cutoff)

    def test_multiple_observations_keep_one_report_and_one_miss(self):
        first = self.post(
            self.report(cause="delay", reference="P", person="SIM-b"), "quiet"
        )
        self.assertEqual(
            first["cases"][0]["observations"],
            [dict(serial=1, history_index=0, observed_at=None)],
        )
        self.post(event("confirm", ME) | dict(release="withheld"), "quiet")
        update = event("observe", "Assigned mechanic") | dict(
            person="SIM-w", observed_minute=150, release="partial"
        )
        second = self.post(update, "quiet")
        self.assertEqual(second["cases"][0]["bemsids"], ["SIM-w", "SIM-b"])
        with self.assertRaisesRegex(ValueError, "already in the team log"):
            self.post(update, "quiet")
        self.post(event("observe", "Shift lead") | dict(observed_minute=479))
        closed = self.post(event("confirm", IE) | dict(release="withheld"))
        (case,) = closed["cases"]
        self.assertEqual(case["history"][2]["person"], "SIM-w")
        note = case["observations"][1]
        self.assertEqual(note["history_index"], 2)
        self.assertEqual(note["serial"], 3)
        self.assertEqual(
            note["observed_at"], review.stamp(self.model.plans["quiet"].source.at + 150)
        )
        self.assertEqual(case["status"], "No relief")
        self.assertEqual(case["release"], "unknown")
        self.assertIn("partial", case["reason"])
        self.assertEqual(
            next(d["reports"] for d in closed["duties"] if d["job"] == "J"), [1]
        )
        self.assertEqual(closed["miss_census"]["both"], 1)
        self.assertEqual(len(self.read("quiet")["cases"][0]["observations"]), 2)
        self.assertEqual(closed["score"]["raw"], closed["score"]["adjusted"])
        with self.assertRaisesRegex(ValueError, "partial"):
            self.post(event("approve", review.INDEPENDENT))

    def test_observation_cannot_retarget_or_approve(self):
        self.post(self.report(cause="material"))
        for fields in (
            dict(by=ME),
            dict(id=True),
            dict(id=9),
            dict(by="Manager", person="SIM-w"),
            dict(person="SIM-q"),
            dict(observed_minute=-1),
            dict(observed_minute=True),
            dict(observed_minute=480),
            dict(release="partial"),
            dict(cause="tool"),
            dict(job="F"),
            dict(reference="other"),
            dict(minutes=80),
            dict(at="quiet"),
        ):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.post(event("observe", "Assigned mechanic") | fields)
        updated = self.post(event("observe", "Manager"))
        self.assertEqual(updated["version"], 2)
        self.assertEqual(updated["cases"][0]["pending"], ["Fulfillment"])
        self.assertEqual(updated["cases"][0]["relieved"], 0)

    def test_late_conflict_routes_back_without_automatic_score_change(self):
        approved = self.approve()
        self.post(event("observe", "Manager") | dict(release="partial"), "late")
        original = self.read("busy", opening="quiet")
        self.assertFalse(original["cases"][0]["recheck"])
        later = self.read("late", opening="quiet")
        self.assertTrue(later["cases"][0]["recheck"])
        self.assertEqual(later["score"], approved["score"])

        def count(at="late", **options):
            return self.read(
                at, performance=dict(period="shift", opening="quiet") | options
            )["rechecks"]

        self.assertEqual(count("busy"), 0)
        self.assertEqual(count(), 1)
        self.assertEqual(count(level="team", unit="work"), 1)
        self.assertEqual(count(level="team", unit="qa"), 0)
        self.assertEqual(count(opening="busy"), 0)
        self.post(event("reverse", review.INDEPENDENT), "late")
        self.assertEqual(count(), 0)
        self.assertEqual(
            self.read("late", opening="quiet")["score"]["adjusted"]["E"], 0
        )
        self.assertEqual(
            self.read("busy", opening="quiet")["score"]["adjusted"]["E"], 80
        )

    def test_get_scores_is_readonly_and_never_takes_feedback_in_a_query(self):
        from workspace import App
        from hosted import Review as Hosted
        from types import SimpleNamespace

        route = "/api/v1/blocker-review"
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "shared score data.db"
            path.touch()
            view = SimpleNamespace(path=path)
            packet = self.request()
            query = packet | dict(period="shift", opening="quiet")
            empty = App.read(view, route, query)
            self.assertEqual(empty["storage"], "local")
            self.assertEqual(empty["version"], 0)
            self.assertEqual(path.read_bytes(), b"")
            review.serve(self.request(event=self.report(), version=0), path)
            expected = review.serve(
                self.request(performance=dict(period="shift", opening="quiet")), path
            )
            before = path.read_bytes()
            current = App.read(view, route, query)
            self.assertEqual(current, expected)
            self.assertEqual(current["handoff"]["reported"], 1)
            self.assertNotIn("cases", current)
            self.assertIsNone(current["appended"])
            hosted = Hosted(view).read(route, query)
            self.assertEqual(hosted["storage"], "tab")
            self.assertEqual(hosted["handoff"]["reported"], 0)
            for field in ("event", "journal", "version", "note", "shift", "actor"):
                with self.subTest(field=field), self.assertRaises(ValueError):
                    App.read(view, route, query | {field: "do not submit this"})
            with self.assertRaises(Conflict):
                App.read(view, route, query | dict(plan_id="wrong"))
            self.assertEqual(before, path.read_bytes())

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
