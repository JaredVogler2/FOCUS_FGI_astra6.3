"""Adversarial checks on the separate backward ordering proof."""

from itertools import permutations
from random import Random
import unittest
from fleet_certificate import Packing
from fleet_order_check import prove


class ReverseTests(unittest.TestCase):
    def test_reverse_with_small_exhaustive_orders(self):
        rng = Random(291)
        for n in range(1, 8):
            for odd in [False, True]:
                names = tuple(range(n))
                d = tuple(rng.randrange(1, 7) for _ in names)
                width = sum(d)
                buckets = tuple(
                    sorted(set([width, *[rng.randint(1, width) for _ in names]]))
                )
                costs = tuple(
                    tuple(sorted(rng.randint(1, 200) for _ in buckets)) for _ in names
                )
                m = Packing(names, d, buckets, costs, 48)
                step = tuple(
                    rng.randrange(-999, 999) * (10**40 if odd else 1) for _ in buckets
                )

                def value(seq):
                    total = m.constant
                    t = 0
                    for i in seq:
                        t += d[i]
                        total += next(
                            v for cap, v in zip(buckets, costs[i]) if cap >= t
                        )
                    return total

                choices = [(value(a), a) for a in permutations(names)]
                amount, first = min(choices)
                high, last = max(choices)
                self.assertGreaterEqual(prove(m, first, amount, 7, step), 1)
                if amount < high:
                    with self.assertRaisesRegex(ValueError, "cheaper"):
                        prove(m, last, high, 7, step)
                with self.assertRaisesRegex(ValueError, "attain"):
                    prove(m, first, amount - 1, 7, step)

    def test_limit_never_proves(self):
        m = Packing(("a", "b"), (2, 1), (1, 2, 3), ((1, 10, 25), (1, 2, 3)), 0)
        self.assertGreater(prove(m, ["a", "b"], 13, 1, [0] * 3), 1)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            prove(m, ["a", "b"], 13, 1, [0] * 3, max_states=1)
        for order, step in [(("a", "a"), [0] * 3), (("a", "b"), [0, 0, 1.2])]:
            with self.assertRaisesRegex(ValueError, "Invalid"):
                prove(m, order, 13, 1, step)
