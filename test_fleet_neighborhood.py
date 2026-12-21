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
from model import Edge, Rule
from test_fleet_suffix import scattered, witnessed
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
            {"after": 16},
            {"seconds": float("nan")},
            {"deadline": float("inf")},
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

    def test_mandatory_single_seat_mentor_stays_fixed(self):
        c = reversal()
        people = {n: replace(p, pool="mentor") for n, p in c.slots[0].roster.items()}
        c = replace(
            c,
            jobs={k: replace(j, roles=("mentor",)) for k, j in c.jobs.items()},
            slots=tuple(replace(s, roster=people) for s in c.slots),
        )
        p = decode(c, "AB")
        self.assertTrue(verify(c, p))
        self.assertEqual(Neighborhood(c, p).fixed, {"A", "B"})
        self.assertIs(improve(c, p, group=2).plan, p)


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

    def test_integer_copies_preserve_named_paths_and_fixed_boundaries(self):
        tasks = []
        for a, offset in [("A", 0), ("B", 2)]:
            for i in range(2):
                k = a + str(i)
                tasks.extend(
                    (
                        (k, offset, [f"W{i}"], 60, ()),
                        (k + "end", offset + 1, [f"W{i}"], 60, (Edge(k),)),
                    )
                )
        c, p = witnessed(
            {"A": Rule(((0, 1),), "release"), "B": Rule(((0, 10),), "release")},
            tasks,
            turns=4,
        )
        model = Neighborhood(c, p)
        groups, domains = model.families(0, 4, 3)
        self.assertEqual(len(domains), 8)
        self.assertEqual(len(groups), 4)
        self.assertTrue(all(len(group) == 2 for group in groups.values()))
        result = improve(c, p, group=2, width=4, radius=3)
        self.assertEqual(result.status, "COMPLETE")
        self.assertTrue(verify(c, result.plan))
        self.assertEqual(p.total - result.plan.total, 1350)
        self.assertEqual({b.key for b in result.plan.work}, set(c.jobs))
        # Different legal positions require a separate copy, despite the
        # same durations, demands, credentials and incumbent slots.
        altered = replace(
            c, jobs={**c.jobs, "B1": replace(c.jobs["B1"], earliest=c.slots[2].start)}
        )
        self.assertTrue(verify(altered, p))
        groups, _ = Neighborhood(altered, p).families(0, 4, 3)
        self.assertEqual(len(groups), 6)
        self.assertIs(improve(altered, p, group=2, width=4, radius=3).plan, p)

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
