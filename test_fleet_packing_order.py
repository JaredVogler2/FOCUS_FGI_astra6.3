"""Check the post-selection ranking screen independently of its large runs."""

from bisect import bisect_left
from itertools import permutations
import unittest

from experiments.packing_order import near, proposals
from fleet_baseline import baseline
from fleet_cases import six_aircraft, interlocked
from fleet_certificate import Packing
from fleet_cost import compare
from fleet_dispatch import SearchLimit
from verify import verify


class PackingOrderTests(unittest.TestCase):
    def test_displacement_and_ends(self):
        keys = tuple("ABCDEF")
        p = Packing(
            keys,
            (2, 3, 1, 5, 3, 1),
            (2, 4, 5, 7, 10, 15),
            (
                (4, 10, 30, 70, 90, 95),
                (1, 15, 18, 19, 75, 215),
                (0, 0, 25, 84, 122, 378),
                (12, 25, 48, 51, 76, 82),
                (8, 21, 79, 80, 82, 100),
                (10, 11, 22, 27, 32, 77),
            ),
            42,
        )

        def score(order, offset):
            amount = p.constant
            end = 0
            for a in order:
                i = p.names.index(a)
                end += p.demand[i]
                index = min(len(p.capacity) - 1, offset + bisect_left(p.capacity, end))
                amount += p.cost[i][index]
            return amount

        def displacement(order):
            return max(abs(i - keys.index(a)) for i, a in enumerate(order))

        for d in (0, 1, 2, 3, 5):
            for offset in (0, 2):
                order, cost, _ = near(p, keys, d, offset=offset)
                self.assertEqual(sorted(order), sorted(keys))
                self.assertLessEqual(displacement(order), d)
                self.assertEqual(score(order, offset), cost)
                self.assertEqual(
                    cost,
                    min(
                        score(seq, offset)
                        for seq in permutations(keys)
                        if displacement(seq) <= d
                    ),
                )
        with self.assertRaises(SearchLimit):
            near(p, keys, deadline=0)
        with self.assertRaises(ValueError):
            near(p, keys[:-1])

    def test_coverage_and_verified_hard_rules(self):
        for case in [six_aircraft(), interlocked(blocked=True)]:
            base = baseline(case)
            result, trials = proposals(case, base, sorted(base.finish))
            self.assertTrue(verify(case, result))
            self.assertTrue(compare(base, result).comparable)
            if base.total is None:
                self.assertIsNone(result.total)
                self.assertTrue(
                    all(
                        x["full_change"] is None
                        for x in trials
                        if x["phase"] == "verify"
                    )
                )
            else:
                self.assertEqual(result.total, 2925)
