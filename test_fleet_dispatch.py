"""Raw challenger checks. No incumbent guard can hide dispatcher errors here."""

from dataclasses import replace
from time import perf_counter
import unittest

from fleet_cases import DUE, interlocked, reversal, six_aircraft, row, unit
from fleet_dispatch import MissedLock, Network, SearchLimit
from fleet_oracle import exact
from inspection_demo import snapshot
from model import Booking, Edge
from verify import verify


class DispatchTests(unittest.TestCase):
    def test_known_optimum(self):
        for c in [
            six_aircraft(),
            reversal(),
            reversal(True),
            interlocked(),
            interlocked(blocked=True),
        ]:
            n = Network(c)
            order = n.dispatch_order()
            oracle = exact(c)
            for priority in ("critical", "flow"):
                for o in (order, n.refine_order(order)):
                    p = n.generate(o, mode=priority)
                    self.assertTrue(verify(c, p))
                    self.assertEqual(p.penalties, oracle.plan.penalties)
                    self.assertEqual(p.blocked, oracle.plan.blocked)

    def test_missed_pin_and_time_limit(self):
        c = reversal()
        bad = replace(c, locks=(Booking("A", c.slots[0].start, ("Reserve",)),))
        n = Network(bad)
        with self.assertRaises(MissedLock):
            n.generate(n.dispatch_order())
        with self.assertRaises(SearchLimit):
            n.generate(n.dispatch_order(), deadline=perf_counter() - 1)
        with self.assertRaises(SearchLimit):
            n.refine_order(n.dispatch_order(), deadline=0)
        with self.assertRaises(ValueError):
            n.generate(("A",))

    def test_constrained_failure_does_not_drop_a_group(self):
        base = reversal()
        # An expired window must not prevent a same-class operation at this start.
        jobs = {"A": unit("A", latest=DUE + 30), "A-later": unit("A"), "B": unit("B")}
        c = replace(base, jobs=jobs, rows=(row("A", ["A", "A-later"]), row("B", ["B"])))
        p = Network(c).generate("AB")
        self.assertTrue(verify(c, p))
        self.assertEqual({b.key for b in p.work}, {"A-later", "B"})
        self.assertEqual(p.blocked, {"A": "no placement within horizon"})

    def test_cross_aircraft_predecessor_and_unplaced_reasons(self):
        root = reversal()
        c = replace(root, jobs={"A": unit("A", parents=(Edge("B"),)), "B": unit("B")})
        n = Network(c)
        p = n.generate("AB")
        self.assertEqual([b.key for b in p.work], ["B", "A"])
        self.assertTrue(verify(c, p))
        for b in [
            unit("B", requirements=None),
            unit("B", parts=("missing",)),
            unit("B", parents=(Edge("A"),)),
            unit("B", tool="unavailable"),
        ]:
            d = replace(c, jobs={**c.jobs, "B": b})
            p = Network(d).generate("AB")
            self.assertTrue(verify(d, p))
            self.assertEqual(len(p.blocked), 2)
            self.assertEqual(p.blocked["A"], "unresolved dependency or cycle")

    def test_estimates_cannot_enter_dispatch(self):
        for i in range(4):
            c = snapshot(i)[0]
            n = Network(c)
            p = n.generate(n.dispatch_order(), conserve=True)
            self.assertTrue(verify(c, p))
            first = {s.start for s in c.slots if s.shift == c.slots[0].shift}
            self.assertFalse(
                {b.key for b in p.work if b.start in first} & c.inspections.deferred
            )
