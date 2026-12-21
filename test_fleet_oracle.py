"""Checks against hand-computed costs and deliberately incomparable coverage."""

from dataclasses import replace
from time import perf_counter
import unittest

from fleet_baseline import baseline
from fleet_cases import DUE, interlocked, reversal, six_aircraft
from fleet_cost import better, compare
from fleet_oracle import exact
from planner import decode
from verify import verify


class OracleTests(unittest.TestCase):
    def test_3600_and_2925(self):
        c = six_aircraft()
        incumbent = baseline(c)
        witness = decode(c, "BACDEF")
        self.assertTrue(verify(c, witness))
        r = exact(c)
        self.assertEqual((incumbent.total, witness.total), (3600, 2925))
        self.assertEqual((r.status, r.lower_bound, r.feasible), ("OPTIMAL", 2925, 720))
        self.assertEqual(r.plan.total, 2925)
        self.assertEqual(compare(incumbent, r.plan).total_change, -675)
        self.assertEqual([b.key for b in r.plan.work][:2], ["B", "A"])
        self.assertAlmostEqual(
            (incumbent.total / r.plan.total - 1) * 100, 23.076923, places=5
        )

    def test_reverse_only_the_time_sensitive_tiers(self):
        forward, reverse = reversal(), reversal(True)
        self.assertEqual(replace(forward, rules=reverse.rules), reverse)
        for c, preferred, delta in [(forward, "B", -675), (reverse, "A", 675)]:
            base, swap = decode(c, "AB"), decode(c, "BA")
            for p in [base, swap]:
                self.assertTrue(verify(c, p))
            self.assertEqual(compare(base, swap).total_change, delta)
            self.assertEqual(better(base, swap), delta < 0)
            r = exact(c)
            self.assertEqual(
                (r.status, r.plan.total, r.plan.work[0].key),
                ("OPTIMAL", 375, preferred),
            )

    def test_cross_aircraft_and_unpriced_case(self):
        for blocked in [False, True]:
            c = interlocked(blocked=blocked)
            r = exact(c)
            self.assertEqual(r.feasible, 2)
            self.assertEqual(r.covered_bound, 2385)
            self.assertEqual(r.plan.finish["A"], DUE + 240)
            self.assertEqual(r.plan.finish["C"], DUE + 300)
            self.assertEqual(r.plan.penalties["B"], 525)
            self.assertTrue(set(c.locks) <= set(r.plan.work))
            self.assertTrue(verify(c, r.plan))
            if blocked:
                self.assertEqual(r.status, "EXHAUSTED_WITH_UNKNOWNS")
                self.assertIsNone(r.plan.finish["D"])
                self.assertIsNone(r.plan.total)
                self.assertIsNone(r.lower_bound)
                self.assertEqual(r.plan.blocked, {"D": "parts"})
            else:
                self.assertEqual(r.lower_bound, 2385)

    def test_unlike_unknowns_are_not_savings(self):
        c = reversal()
        missing = []
        for a in c.rules:
            case = replace(c, jobs={**c.jobs, a: replace(c.jobs[a], hold=True)})
            missing.append(exact(case).plan)
        report = compare(*missing)
        self.assertFalse(report.comparable)
        self.assertEqual(report.gained_finish, ("A",))
        self.assertEqual(report.lost_price, ("B",))
        self.assertIsNone(report.total_change)
        self.assertIsNone(report.covered_change)
        self.assertFalse(better(*missing))
        with self.assertRaisesRegex(ValueError, "eligible fleet"):
            compare(missing[0], baseline(interlocked()))

    def test_bounds_and_limits_preserve_verified_incumbent(self):
        c = six_aircraft()
        p = baseline(c)
        for kwargs in (dict(node_limit=30), dict(deadline=perf_counter() - 1)):
            result = exact(c, incumbent=p, **kwargs)
            self.assertEqual(result.status, "LIMIT")
            self.assertEqual(result.lower_bound, 0)
            self.assertIs(result.plan, p)
        narrow = exact(c, incumbent=p, free={"A", "B"})
        self.assertEqual(narrow.status, "NEIGHBORHOOD_EXHAUSTED")
        self.assertIsNone(narrow.lower_bound)
        self.assertEqual(narrow.plan.total, 2925)
        self.assertEqual(narrow.plan.work[2:], p.work[2:])

    def test_infeasible_and_no_consumable_input(self):
        c = six_aircraft()
        short = exact(replace(c, slots=c.slots[:-1]))
        self.assertEqual(short.status, "INFEASIBLE_REQUIRED")
        self.assertIsNone(short.plan)
        unpriced = exact(replace(c, rules={}))
        self.assertEqual(unpriced.status, "EXHAUSTED_WITH_UNKNOWNS")
        self.assertIsNone(unpriced.plan.total)
        self.assertIsNone(unpriced.covered_bound)
