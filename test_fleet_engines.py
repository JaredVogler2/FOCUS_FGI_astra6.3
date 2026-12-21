"""The alternative optimization engines get the same physical problem."""

from importlib.util import find_spec
import unittest

from experiments.solver_comparison import SAMPLES, evaluate
from experiments.turns import draw
from fleet_baseline import baseline
from fleet_cases import six_aircraft
from fleet_neighborhood import Neighborhood
from planner import decode


class Engines(unittest.TestCase):
    @unittest.skipUnless(
        find_spec("ortools") and find_spec("scipy"),
        "Optional paired optimization engines",
    )
    def test_matching_integer_optima_and_movement_costs(self):
        cases = [(six_aircraft(), None), (draw(711), 711), (draw(712), 712)]
        for c, seed in cases:
            p = baseline(c) if seed else decode(c, "ABCDEF")
            results = [
                evaluate(Neighborhood(c, p), 0, len(c.slots), 5, solver)
                for solver in ("highs", "cp-sat")
            ]
            a, b = results
            self.assertTrue(a["fingerprint"])
            for key in ("fingerprint", "status", "covered_decrease", "moved", "total"):
                self.assertEqual(a[key], b[key])
            self.assertTrue(a["verified"] and b["verified"])
            self.assertEqual(a["status"], "RESTRICTED_OPTIMUM")
            if seed is None:
                self.assertEqual(a["total"], 2925)
                self.assertEqual(a["moved"], 2)
                self.assertEqual(a["full_decrease"], 675)
            elif seed == 712:
                self.assertIsNone(a["full_decrease"])
                self.assertIsNone(a["total"])

    def test_registered_development_windows(self):
        self.assertEqual(len(set(SAMPLES)), 8)
        self.assertIn(("initial", 348, 372, 2), SAMPLES)
        self.assertEqual({r[0] for r in SAMPLES}, {"initial", "busy", "removal"})
