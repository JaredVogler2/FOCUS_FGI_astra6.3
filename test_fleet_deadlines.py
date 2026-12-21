"""Test economic screening independently of the physical solver and verifier."""

from collections import Counter
from dataclasses import replace
from importlib.util import find_spec
from itertools import product
from random import Random
import unittest

from experiments.turns import DEVELOPMENT, draw
from fleet_baseline import baseline
from fleet_cost import compare
from fleet_deadlines import bands_fit, restrict, releases
from fleet_cases import reversal
from fleet_neighborhood import improve, Neighborhood, Model
from fleet_oracle import exact
from model import Rule
from planner import decode
from test_fleet_suffix import scattered
from verify import verify


class DeadlineTests(unittest.TestCase):
    def test_interval_capacity_against_brute_force(self):
        # No holes here. For individual seats on one resource the
        # consecutive-interval test is both necessary and sufficient.
        random = Random(8271)
        for _ in range(325):
            caps = tuple(random.randrange(3) for _ in range(4))
            seats = [
                tuple(sorted(random.choices(range(4), k=2)))
                for _ in range(random.randrange(7))
            ]
            solution = False
            for starts in product(*(range(i, j + 1) for i, j in seats)):
                demand = Counter(starts)
                if all(demand[i] <= caps[i] for i in range(4)):
                    solution = True
                    break
            loads = [(*band, count) for band, count in Counter(seats).items()]
            self.assertEqual(solution, bands_fit(caps, loads))
        # Neither prefix nor suffix alone sees this overload.
        self.assertFalse(bands_fit([3, 1, 1, 3], [(1, 2, 3)]))

    def test_last_deadline_for_equal_price_and_size_fallback(self):
        c = reversal()
        c = replace(
            c, rules={**c.rules, "A": Rule(((0, 2), (75, 0), (200, 10)), "release")}
        )
        p = decode(c, "AB")
        n = Neighborhood(c, p)
        m = Model()
        x = n.positions(0, 2, 1, m)
        current, groups = releases(n, 0, 2, x, m)
        self.assertEqual(current, p.total)
        self.assertEqual(groups["A"], {150: c.slots[1].start + 60})
        self.assertIsNone(restrict(n, 0, 2, x, m, limit=1))
        self.assertEqual(m.profiles, 0)
        self.assertEqual(restrict(n, 0, 2, x, m), 750)

    def test_no_screen_exceeds_optimum_on_cross_aircraft_inspections(self):
        # All six turns have a shared fixture and two inspections coupled
        # to the other aircraft. The seventh (when present) is forced out.
        from fleet_cost import known_subtotal

        for seed in DEVELOPMENT[:3]:
            c = draw(seed)
            base = baseline(c)
            n = Neighborhood(c, base)
            model = Model()
            x = n.positions(0, len(c.slots), len(c.slots), model)
            maximum = restrict(n, 0, len(c.slots), x, model, limit=1_000_000)
            self.assertIsNotNone(maximum)
            self.assertGreater(model.excluded, 0)
            self.assertLessEqual(known_subtotal(base) - maximum, exact(c).covered_bound)


@unittest.skipUnless(find_spec("scipy"), "Window comparison needs SciPy")
class CompareModels(unittest.TestCase):
    def test_same_economics_and_number_of_shifted_jobs(self):
        excluded = proposals = partial = 0
        for i in range(84):
            if i >= 72:
                c = draw(712 + 4 * (i % 3))
                base = baseline(c)
                self.assertIsNone(base.total)
            elif i % 4 == 0:
                c = draw(711 + i % 12)
                base = baseline(c)
                # Change the starting order to expose additional feasible edges.
                if i % 8:
                    base = decode(c, sorted(base.finish, reverse=True))
            else:
                c, base = scattered(i)
            args = dict(width=4 + i % 5, group=1 + i % 3, radius=1 + i % 4)
            outcomes = []
            for mode in (False, True):
                result = improve(c, base, profiles=mode, **args)
                self.assertEqual(result.status, "COMPLETE")
                self.assertTrue(verify(c, result.plan))
                old = {b.key: b.start for b in base.work}
                diff = compare(base, result.plan)
                self.assertTrue(diff.comparable)
                partial += result.plan.total is None
                outcomes.append(
                    (
                        diff.covered_change,
                        sum(old[b.key] != b.start for b in result.plan.work),
                    )
                )
                excluded += sum(s.excluded for s in result.slices)
                proposals += sum(s.profiles for s in result.slices)
            with self.subTest(i=i):
                self.assertEqual(*outcomes)
        self.assertGreater(proposals, excluded)
        self.assertGreater(excluded, 0)
        self.assertGreater(partial, 0)
