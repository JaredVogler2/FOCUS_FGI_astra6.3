"""A real opportunity and its protected and unlike-resource counterparts."""

from dataclasses import replace
import unittest

from experiments.last_slot import compress
from fleet_cases import shared, row, unit
from fleet_oracle import candidate
from model import Booking, Rule
from verify import verify


class TailTests(unittest.TestCase):
    def test_donor_and_protection(self):
        c = shared({a: Rule(((0, 1),), "release") for a in "AB"}, turns=3)
        c = replace(
            c,
            jobs={**c.jobs, "X": unit("B")},
            rows=(row("A", ("A",)), row("B", ("B", "X"))),
        )
        p = candidate(
            c, [Booking(k, s.start, ("Tech",)) for k, s in zip("XAB", c.slots)], {}
        )
        moved, _, details, _ = compress(c, p)
        self.assertTrue(verify(c, moved))
        self.assertEqual(details, [("A", 1, 75)])
        self.assertEqual(p.total - moved.total, 75)
        for case in (
            replace(c, locks=(p.work[0],)),
            replace(c, jobs={**c.jobs, "X": unit("B", tool="")}),
        ):
            self.assertIs(compress(case, p)[0], p)
