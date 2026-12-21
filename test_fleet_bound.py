"""Compare independent optimistic bounds with exact small optima."""

from dataclasses import replace
from itertools import product
from random import Random
import unittest

from fleet_baseline import baseline
from fleet_bound import lower_bound, knapsack
from fleet_cases import interlocked, reversal, six_aircraft
from fleet_oracle import exact
from fleet_probe import tiered
from model import Rule


class FleetBoundTests(unittest.TestCase):
    def test_known_bounds_and_gaps(self):
        for c, value in [
            (six_aircraft(), 2925),
            (reversal(), 375),
            (reversal(True), 375),
            (interlocked(), 2220),
        ]:
            proof = exact(c)
            bound = lower_bound(c, baseline(c))
            self.assertEqual(bound.total, value)
            self.assertLessEqual(bound.total, proof.lower_bound)
            self.assertLessEqual(bound.earliest_only, bound.total)
            self.assertEqual(bound, lower_bound(c, proof.plan))

    def test_only_fixed_coverage(self):
        c = interlocked(blocked=True)
        bound = lower_bound(c, baseline(c))
        self.assertIsNone(bound.total)
        self.assertEqual(bound.aircraft, ("A", "B", "C"))
        self.assertEqual(bound.covered, 2220)
        d = replace(c, rules={})
        self.assertIsNone(lower_bound(d, baseline(d)).covered)

    def test_nonlinear_and_large_integer_rates(self):
        for seed in (1, 4, 5, 7, 9):
            c = tiered(seed)
            if seed == 7:
                c = replace(
                    c,
                    rules={
                        **c.rules,
                        "A": Rule(((0, 10**15), (120, 0)), "handoff", 60),
                    },
                )
            optimal = exact(c)
            self.assertLessEqual(
                lower_bound(c, optimal.plan).total, optimal.lower_bound
            )

    def test_upper_bound_on_retired_rates(self):
        rng = Random(72)
        for multiplier in (1, 10**15):
            for _ in range(5):
                weights = [rng.randrange(0, 12) * multiplier for _ in range(7)]
                needs = [rng.randrange(0, 10) for _ in weights]
                answer = knapsack(weights, needs)
                for cap in range(0, sum(needs) + 2, 3):
                    brute = max(
                        sum(w * x for w, x in zip(weights, row))
                        for row in product((0, 1), repeat=len(weights))
                        if sum(n * x for n, x in zip(needs, row)) <= cap
                    )
                    if multiplier == 1:
                        self.assertEqual(answer(cap), brute)
                    self.assertGreaterEqual(answer(cap), brute)
