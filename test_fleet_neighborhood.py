"""Do small exact windows justify a larger search?"""

from dataclasses import replace
from importlib.util import find_spec
from itertools import product
from random import Random
from time import perf_counter
import unittest
from unittest.mock import patch

from fleet_baseline import baseline
from fleet_cases import interlocked, reversal, six_aircraft
from fleet_cost import compare
from fleet_neighborhood import Model, Neighborhood, Outside, assign, improve, unions
from fleet_oracle import exact
from planner import decode
from test_fleet_suffix import scattered
from verify import verify


class MatchingTests(unittest.TestCase):
    def test_hall_conditions_equivalent_to_crew_assignment(self):
        rng = Random(27014)
        for _ in range(160):
            domains = {}
            for i in range(rng.randrange(1, 7)):
                domains[i] = tuple(n for n in range(5) if rng.randrange(3) == 0) or (
                    i % 5,
                )
            solution = any(
                len(set(p)) == len(domains) for p in product(*domains.values())
            )
            sets = [frozenset(group) for group in domains.values()]
            possible = all(
                sum(g <= pool for g in sets) <= len(pool) for pool in unions(sets)
            )
            self.assertEqual(possible, solution)
            if solution:
                chosen = assign(domains)
                self.assertEqual(len(set(chosen.values())), len(domains))
                for i, m in chosen.items():
                    self.assertIn(m, domains[i])
            else:
                with self.assertRaises(ValueError):
                    assign(domains)
        with self.assertRaises(Outside):
            unions([frozenset([i]) for i in range(10)], limit=4)
        with self.assertRaises(ValueError):
            unions([frozenset()])

    def test_protections_and_timeout_leave_verified_assignment(self):
        c = six_aircraft()
        base = baseline(c)
        with patch.object(Model, "solve", return_value=(None, 1)):
            result = improve(c, base, group=6)
            self.assertEqual(result.status, "LIMIT")
            self.assertIs(base, result.plan)
        result = improve(c, base, deadline=perf_counter() - 1)
        self.assertEqual(result.status, "LIMIT")
        self.assertIs(base, result.plan)
        for setting in (
            {"width": 0},
            {"group": 0},
            {"radius": True},
            {"nodes": -2},
            {"seconds": 0},
        ):
            with self.assertRaises(ValueError):
                improve(c, base, **setting)

    def test_unsafe_duty_and_fixed_inspection_cannot_move(self):
        c = interlocked(blocked=True)
        base = baseline(c)
        h = Neighborhood(c, base)
        self.assertTrue({"C", "A-prep", "A-witness"} <= h.fixed)
        self.assertNotIn("D", h.due)
        case = six_aircraft()
        slots = tuple(
            replace(s, roster={n: replace(p, budget=400) for n, p in s.roster.items()})
            for s in case.slots
        )
        # Five full jobs plus five transfers leave 25 minutes in the
        # legal roster. Adding any further full-length duty is unsafe.
        jobs = dict(case.jobs)
        jobs["F"] = replace(jobs["F"], minutes=25)
        case = replace(case, slots=slots, jobs=jobs)
        base = baseline(case)
        self.assertFalse(base.blocked)
        self.assertEqual(Neighborhood(case, base).fixed, set("ABCDEF"))


@unittest.skipUnless(find_spec("scipy"), "Optional offline MILP screen needs SciPy")
class WindowTests(unittest.TestCase):
    def test_global_six_and_reversals(self):
        for c, initial, total in (
            (six_aircraft(), "ABCDEF", 2925),
            (reversal(), "AB", 375),
            (reversal(True), "BA", 375),
        ):
            old = decode(c, initial)
            r = improve(c, old, width=6, radius=5, group=6)
            self.assertEqual(r.status, "COMPLETE")
            self.assertTrue(verify(c, r.plan))
            self.assertEqual(old.total - r.plan.total, 675)
            self.assertEqual(r.plan.total, total)
            self.assertEqual(r.plan.total, exact(c).plan.total)
            locked = replace(c, locks=(old.work[0],))
            fixed = improve(locked, old, width=6, radius=5, group=6)
            self.assertTrue(verify(locked, fixed.plan))
            self.assertIn(old.work[0], fixed.plan.work)
            self.assertEqual(fixed.plan.total, exact(locked).plan.total)

    def test_joint_demand_with_unchanged_foreign_coverage(self):
        for seed in range(18):
            c, base = scattered(seed)
            r = improve(c, base, width=4, group=2, radius=2)
            self.assertTrue(verify(c, r.plan))
            self.assertEqual(r.status, "COMPLETE")
            diff = compare(base, r.plan)
            self.assertTrue(diff.comparable)
            self.assertFalse(diff.newly_blocked)
            self.assertEqual(diff.total_change, -sum(x.improvement for x in r.slices))
        case = interlocked(blocked=True)
        p = baseline(case)
        result = improve(case, p, width=5, radius=2, group=5)
        self.assertIsNone(result.plan.total)
        self.assertEqual(result.plan.blocked, p.blocked)
        self.assertTrue(verify(case, result.plan))
