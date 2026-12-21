"""Forward releases are constraints, not actual arrivals or shift commitments."""

from copy import deepcopy
from dataclasses import replace
from unittest import TestCase

from etrac import Operation, stamp
from fleet_cases import DUE, shared
from fleet_search import optimize
from forward_projection import check, project
from forward_supply import Release
from forward_verify import audit_projection
from inspection_demo import IMPACT, LINE, PART, snapshot
from model import Booking, Edge, Rule
from planner import solve
from verify import verify


INDEX = {"first": Operation("0001", "first")}


def fitting(at, *, key="first", line="0001", token="fitting", cutoff=DUE, **changes):
    return (
        dict(
            etrac_id=token,
            part_number="SIM-PART",
            soi=key,
            line_number=line,
            ecd=stamp(at) if at is not None else None,
            effective_at=stamp(cutoff - 15),
            recorded_at=stamp(cutoff),
        )
        | changes
    )


def linked():
    c = shared({a: Rule(((0, 2), (90, 9)), "release") for a in "AB"}, turns=7)
    j = c.jobs["A"]
    return replace(
        c,
        rows=(replace(c.rows[0], open_jobs=("first", "next")), c.rows[1]),
        jobs={
            "first": j,
            "next": replace(j, parents=(Edge("first"),)),
            "B": replace(c.jobs["B"], parents=(Edge("next"),)),
        },
    )


class Forward(TestCase):
    def test_exact_ecd_then_successor_then_other_aircraft(self):
        c = linked()
        saved = deepcopy(c)
        view = project(c, [fitting(DUE + 90)], INDEX)
        result = check(view, optimize(view.expected, "search").plan)
        self.assertTrue(result.complete)
        self.assertEqual(
            [(b.start - DUE, b.key) for b in result.forecast.work],
            [(90, "first"), (165, "next"), (240, "B")],
        )
        self.assertEqual(result.forecast.finish, {"A": DUE + 225, "B": DUE + 300})
        self.assertEqual(result.forecast.total, (180 + 135 * 9) + (180 + 210 * 9))
        self.assertEqual(result.conditional, {"first", "next", "B"})
        self.assertFalse(result.firm.work)
        self.assertIsNone(result.firm.total)
        self.assertEqual(view.physical.receipts, c.receipts)
        self.assertEqual(view.expected.receipts, c.receipts)
        with self.assertRaisesRegex(ValueError, "parts"):
            verify(view.physical, result.forecast)
        self.assertEqual(c, saved)

    def test_two_missing_parts_wait_for_later_ecd_and_both_actuals(self):
        one = fitting(DUE + 89)
        two = fitting(DUE + 91, token="two")
        for got in (0, 1, 2):
            rows = [
                p | ({"actual_arrival": stamp(DUE - 2)} if i < got else {})
                for i, p in enumerate((one, two))
            ]
            view = project(linked(), rows, INDEX)
            result = check(view, solve(view.expected))
            self.assertEqual(
                result.forecast.work[0].start, DUE + (15 if got == 2 else 165)
            )
            self.assertEqual(len(result.firm.work), 3 if got == 2 else 0)
            self.assertTrue(result.complete)
        absent = project(linked(), [one, two | {"ecd": None}], INDEX)
        plan = check(absent, solve(absent.expected))
        self.assertFalse(plan.complete)
        self.assertEqual(plan.forecast.blocked["first"], "parts")
        self.assertIsNone(plan.forecast.total)

    def test_revised_ecd_arrival_and_reopened_impact_are_different_snapshots(self):
        c = linked()
        progress = []
        for revision in (
            fitting(DUE + 200),
            fitting(DUE + 50),
            fitting(DUE + 400, actual_arrival=stamp(DUE)),
            fitting(DUE + 300, status="reopened"),
        ):
            view = project(c, [revision], INDEX)
            progress.append(check(view, solve(view.expected)))
        self.assertEqual(
            [x.forecast.work[0].start - DUE for x in progress], [240, 90, 15, 315]
        )
        self.assertEqual([len(x.firm.work) for x in progress], [0, 0, 3, 0])

    def test_hold_estimate_and_part_gate_are_independent(self):
        c = linked()
        c = replace(
            c,
            rows=(replace(c.rows[0], active_constraints=("review", "stop")), c.rows[1]),
        )
        first = Release("A", "review", DUE, DUE + 240)
        other = Release("A", "stop", DUE - 1, DUE + 120)
        for observed in (
            (),
            (first,),
            (first, replace(other, estimated=DUE - 1)),
            (first, other),
        ):
            g = project(c, [fitting(DUE + 90)], INDEX, observed)
            result = check(g, solve(g.expected))
            self.assertFalse(result.firm.work)
            self.assertEqual(result.complete, observed == (first, other))
        self.assertEqual(result.forecast.work[0].start, DUE + 240)
        self.assertEqual(g.physical.rows, c.rows)
        self.assertEqual(g.expected.rows[0].active_constraints, ())
        self.assertTrue(result.conditional)

    def test_protected_and_safety_limits_do_not_yield_to_ecd(self):
        c = linked()
        c = replace(c, locks=(Booking("first", DUE + 15, ("Tech",)),))
        with self.assertRaisesRegex(ValueError, "protected"):
            solve(project(c, [fitting(DUE + 90)], INDEX).expected)
        case = replace(
            c, locks=(), jobs=c.jobs | {"next": replace(c.jobs["next"], hold=True)}
        )
        view = project(case, [fitting(DUE + 15)], INDEX)
        result = check(view, solve(view.expected))
        self.assertFalse(result.complete)
        self.assertEqual(result.forecast.blocked["next"], "hold")

    def test_independent_check_rejects_false_window_price_and_arrival(self):
        view = project(linked(), [fitting(DUE + 90)], INDEX)
        p = check(view, solve(view.expected))
        for suspect in (
            replace(view, parts=(replace(view.parts[0], used=DUE + 15),)),
            replace(view, parts=(replace(view.parts[0], capped=True),)),
            replace(
                view, expected=replace(view.expected, receipts=frozenset({"fitting"}))
            ),
            replace(
                view,
                expected=replace(
                    view.expected,
                    jobs=view.expected.jobs
                    | {"next": replace(view.expected.jobs["next"], tool="")},
                ),
            ),
        ):
            with self.assertRaises(ValueError):
                audit_projection(suspect, p.forecast, p.firm)
        with self.assertRaises(ValueError):
            audit_projection(
                view, replace(p.forecast, penalties={"A": 1, "B": 2}), p.firm
            )
        with self.assertRaises(ValueError):
            audit_projection(view, p.forecast, p.forecast)

    def test_material_applies_to_ci_tag_and_its_required_revalidation(self):
        c, p, _ = snapshot(1)
        self.assertEqual(p.blocked[IMPACT], "parts")
        part = fitting(
            c.cutoff + 60, key=IMPACT, line=LINE, token=PART, cutoff=c.cutoff
        )
        view = project(c, [part], {IMPACT: Operation(LINE, IMPACT)})
        checked = check(view, solve(view.expected))
        orders = {b.key: b.start for b in checked.forecast.work}
        self.assertGreaterEqual(orders[IMPACT], c.cutoff + 60)
        self.assertGreater(orders["CHECK-01"], orders[IMPACT])
        self.assertTrue({IMPACT, "CHECK-01", "FINAL-RELEASE"} <= checked.conditional)
        self.assertIsNone(checked.firm.total)
        self.assertTrue(checked.complete)

    def test_material_on_ci_baseline_also_delays_its_opening(self):
        c, _, _ = snapshot(0)
        key = "CHECK-01"
        part = fitting(c.cutoff + 60, key=key, line=LINE, cutoff=c.cutoff)
        view = project(c, [part], {key: Operation(LINE, key)})
        checked = check(view, solve(view.expected))
        phases = {k for k, a in c.inspections.activities.items() if a.baseline == key}
        self.assertEqual(len(phases), 32)
        self.assertTrue(phases <= checked.conditional)
        self.assertTrue(
            all(
                b.start >= c.cutoff + 60
                for b in checked.forecast.work
                if b.key in phases
            )
        )
