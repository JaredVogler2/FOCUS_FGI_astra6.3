from time import perf_counter
import unittest

from fleet_beam import beam
from fleet_cases import six_aircraft, interlocked
from fleet_dispatch import Network, SearchLimit
from fleet_probe import tiered
from verify import verify


class BeamTests(unittest.TestCase):
    def test_ordering_proposes_complete_orders_only(self):
        for c in [six_aircraft(), interlocked(blocked=True), tiered(9)]:
            n = Network(c)
            for method in ("load", "duration"):
                order = beam(n, n.dispatch_order(), method=method)
                self.assertEqual(set(order), set(c.rules))
                if n.uncertain:
                    self.assertEqual(order[-1], "D")
                for mode in ("scarce", "reverse", "overlap"):
                    p = n.generate(order, mode=mode)
                    self.assertTrue(verify(c, p))

    def test_search_cutoff_and_limits(self):
        n = Network(six_aircraft())
        for width in (0, 2049):
            with self.assertRaises(ValueError):
                beam(n, n.dispatch_order(), width=width)
        with self.assertRaises(SearchLimit):
            beam(n, n.dispatch_order(), deadline=perf_counter() - 1)
