"""Reproduce a paired fleet cost, including the aircraft helped by an exchange."""

from copy import deepcopy
from dataclasses import replace
from unittest import TestCase

from decision_repair import Neighborhood, NoRepair, expedited
from decision_study import Trial, evaluate, fleets
from etrac import Operation, stamp
from fleet_cases import DUE, reversal, shared
from fleet_oracle import candidate
from forward_projection import check, project
from model import Booking, Edge, Rule


def seats(c, order, frozen=0, *, part=False):
    c = replace(c, slots=tuple(replace(s, shift=i) for i, s in enumerate(c.slots)))
    v = (
        project(
            c,
            [
                dict(
                    etrac_id="impact",
                    part_number="SIM",
                    soi="A",
                    line_number="01",
                    ecd=stamp(DUE + 90),
                    effective_at=stamp(DUE),
                    recorded_at=stamp(DUE),
                )
            ],
            {"A": Operation("01", "A")},
        )
        if part
        else project(c)
    )
    plan = candidate(
        v.expected,
        [Booking(k, s.start, ("Tech",)) for k, s in zip(order, c.slots, strict=True)],
        {},
    )
    assert check(v, plan).complete
    return Neighborhood(v, plan, frozen)


class TestRepair(TestCase):
    def test_nonlinear_reversal_uses_both_aircraft_and_same_calendar(self):
        for reverse, delta in ((False, -675), (True, 675)):
            lab = seats(reversal(reverse), "AB")
            frozen = deepcopy(lab.plan)
            trial = Trial("last", "job", "Later readiness", {"A": DUE + 90})
            row = evaluate(lab, trial)
            self.assertTrue(row["verified"])
            self.assertEqual(row["cost"]["fleet_delta"], delta)
            self.assertEqual(row["finishes"], {"A": DUE + 150, "B": DUE + 75})
            self.assertEqual(row["exchanges"], 1)
            self.assertEqual(lab.plan, frozen)
            self.assertEqual(evaluate(lab, trial, stored=row), row)

    def test_protected_first_shift_and_nonreciprocal_moves_rejected(self):
        c = reversal()
        for lab in (
            seats(c, "AB", 75),
            seats(replace(c, locks=(Booking("B", DUE + 90, ("Tech",)),)), "AB"),
        ):
            goals = {"A": DUE + 90}
            with self.assertRaises(NoRepair):
                lab.solve(lab.view, goals)
            with self.assertRaisesRegex(ValueError, "protected"):
                lab.verify_patch(
                    lab.view,
                    goals,
                    {
                        "A": Booking("A", DUE + 90, ("Tech",)),
                        "B": Booking("B", DUE + 15, ("Tech",)),
                    },
                )
            result = evaluate(lab, Trial("trial", "job", "Cannot repair", goals))
            self.assertFalse(result["verified"])
            self.assertIsNone(result["cost"])
        lab = seats(c, "AB")
        with self.assertRaisesRegex(ValueError, "reciprocal"):
            lab.verify_patch(
                lab.view, {"A": DUE + 90}, {"B": Booking("B", DUE + 15, ("Tech",))}
            )
        with self.assertRaisesRegex(ValueError, "Unmet"):
            lab.verify_patch(lab.view, {"A": DUE + 90}, {})

    def test_no_silent_relaxation_of_tool_crew_and_precedence(self):
        c = reversal()
        for changed in [
            replace(c, jobs=c.jobs | {"B": replace(c.jobs["B"], parents=(Edge("A"),))}),
            replace(c, jobs=c.jobs | {"B": replace(c.jobs["B"], earliest=DUE + 89)}),
            replace(
                c,
                jobs=c.jobs | {"A": replace(c.jobs["A"], tool="special")},
                slots=(replace(c.slots[0], tools={"special": 1}), c.slots[1]),
            ),
            replace(c, jobs=c.jobs | {"A": replace(c.jobs["A"], latest=DUE + 76)}),
        ]:
            lab = seats(changed, "AB")
            with self.assertRaises(NoRepair):
                lab.solve(lab.view, {"A": DUE + 90})
            with self.assertRaises(ValueError):
                lab.verify_patch(
                    lab.view,
                    {"A": DUE + 90},
                    {
                        "A": Booking("A", DUE + 90, ("Tech",)),
                        "B": Booking("B", DUE + 15, ("Tech",)),
                    },
                )
        lab = seats(c, "AB")
        d = Trial("later", "job", "Moved", {"A": DUE + 90})
        row = evaluate(lab, d)
        row["changes"] = [("A", DUE + 90, ("Reserve",)), ("B", DUE + 15, ("Tech",))]
        with self.assertRaises(ValueError):
            evaluate(lab, d, stored=row)

    def test_cross_aircraft_successor_follows_full_job(self):
        c = shared({a: Rule(((0, 1),), "release") for a in "ABCD"})
        c = replace(c, jobs=c.jobs | {"B": replace(c.jobs["B"], parents=(Edge("A"),))})
        lab = seats(c, "ABCD")
        delay = {"A": DUE + 90}
        patch = lab.solve(lab.view, delay)
        alternative = lab.verify_patch(lab.view, delay, patch)
        self.assertEqual([b.key for b in alternative.work], list("CDAB"))
        self.assertEqual(fleets(lab.plan, alternative)["fleet_delta"], 0)
        self.assertGreater(alternative.penalties["B"], lab.plan.penalties["B"])

    def test_expedite_ecd_never_clears_physical_gate(self):
        lab = seats(reversal(), "BA", part=True)
        alt = expedited(lab.view, "impact")
        self.assertEqual(alt.physical, lab.view.physical)
        self.assertEqual(alt.parts[0].used, DUE)
        self.assertIsNone(alt.parts[0].actual_arrival)
        self.assertNotIn("impact", alt.physical.receipts)
        self.assertEqual(lab.view.parts[0].used, DUE + 90)
        trial = Trial(
            "earlier", "expedite", "Earlier estimate", {"A": DUE}, impact="impact"
        )
        self.assertEqual(evaluate(lab, trial)["cost"]["fleet_delta"], 0)
        with self.assertRaises(ValueError):
            expedited(lab.view, "wrong impact")

    def test_different_missing_subsets_and_missing_finish(self):
        plan = seats(reversal(), "AB").plan
        a = replace(plan, finish=plan.finish | {"A": None})
        b = replace(plan, penalties=plan.penalties | {"B": None})
        for x, y in ((a, b), (plan, b), (a, plan)):
            pair = fleets(x, y)
            self.assertFalse(pair["comparable"])
            self.assertIsNone(pair["fleet_delta"])
            self.assertIsNone(pair["matched_delta"])
        self.assertIsNone(fleets(b, b)["fleet_delta"])
        self.assertEqual(fleets(b, b)["matched_delta"], 0)
        self.assertIsNone(fleets(a, a)["forecast_total"])
        with self.assertRaisesRegex(ValueError, "eligible"):
            fleets(plan, replace(plan, finish={"A": None}))
