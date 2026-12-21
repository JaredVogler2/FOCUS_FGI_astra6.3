"""Exercise guards independently of whether a proposal happens to be good."""

from dataclasses import replace
from itertools import permutations
from random import Random
from time import perf_counter
import unittest
from unittest.mock import patch

from fleet_baseline import baseline
from fleet_cases import six_aircraft, interlocked
from fleet_dispatch import Network, SearchLimit
from fleet_exchange import assignment, exchange
from fleet_oracle import exact
from fleet_probe import tiered
from fleet_search import SearchPolicy, optimize
from model import Booking
from planner import decode
from verify import verify


class ExchangeTests(unittest.TestCase):
    def test_integer_assignment_dual_matches_brute_force(self):
        rng = Random(112)
        for n in range(1, 8):
            for _ in range(3):
                costs = [
                    [10**17 + rng.randrange(35) for _ in range(n)] for _ in range(n)
                ]
                chosen, bound = assignment(costs)
                value = min(
                    sum(costs[i][j] for i, j in enumerate(cols))
                    for cols in permutations(range(n))
                )
                self.assertEqual(bound, value)
                self.assertEqual(sorted(chosen), list(range(n)))
        for bad in ([[1, 2]], [[-1]], [[0.1]]):
            with self.assertRaises(ValueError):
                assignment(bad)

    def test_preserve_every_reservation_and_improve_control(self):
        c = six_aircraft()
        before = baseline(c)
        r = exchange(Network(c), before)
        self.assertTrue(verify(c, r.plan))
        self.assertEqual(r.conditional_cost, 2925)
        self.assertEqual(r.changed, (("A", "B"), ("B", "A")))
        self.assertEqual(
            [(b.start, b.crew) for b in before.work],
            [(b.start, b.crew) for b in r.plan.work],
        )
        self.assertFalse(exchange(Network(c), r.plan).changed)

    def test_reject_incompatible_exchanges(self):
        c = six_aircraft()
        first = Booking("A", c.slots[0].start, ("Tech",))
        for d in [
            replace(c, locks=(first,)),
            replace(c, rules={k: v for k, v in c.rules.items() if k != "A"}),
            replace(c, jobs={**c.jobs, "A": replace(c.jobs["A"], tool="")}),
            replace(
                c,
                slots=(*c.slots[:-1], replace(c.slots[-1], allowed=frozenset("BCDEF"))),
            ),
            interlocked(blocked=True),
        ]:
            p = baseline(d)
            r = exchange(Network(d), p)
            self.assertTrue(verify(d, r.plan))
            self.assertFalse(any("A" in g for g in r.groups))

    def test_gap_with_non_monotone_tiers(self):
        c = tiered(5)
        n = Network(c)
        raw = n.generate(n.dispatch_order())
        self.assertTrue(verify(c, raw))
        proof = exact(c)
        self.assertEqual(raw.total - proof.lower_bound, 330)
        self.assertEqual(exchange(n, raw).plan.total, proof.lower_bound)


class SearchTests(unittest.TestCase):
    def test_incumbent_stream_and_label(self):
        c = six_aircraft()
        seen = []

        def collect(name, plan):
            self.assertTrue(verify(c, plan))
            seen.append((name, plan.total))

        result = optimize(c, on_verified=collect)
        self.assertEqual(seen[0], ("baseline-first", 3600))
        self.assertEqual(seen[-1], ("delay", 2925))
        self.assertEqual(result.status, "OPTIMAL")
        self.assertEqual(result.lower_bound, 2925)
        bounded = optimize(c, policy=SearchPolicy(exact_jobs=0))
        self.assertEqual(bounded.label, "best verified plan found")
        self.assertEqual(bounded.lower_bound, 0)
        self.assertEqual(bounded.plan.total, 2925)
        self.assertEqual(optimize(c, "baseline").plan.total, 3600)

    def test_timeout_keeps_a_verified_plan(self):
        c = six_aircraft()
        with self.assertRaises(TimeoutError):
            optimize(c, deadline=perf_counter() - 1)
        with patch.object(Network, "generate", side_effect=SearchLimit):
            solution = optimize(c)
        self.assertEqual(solution.status, "LIMIT")
        self.assertEqual(solution.plan.total, 3600)
        self.assertEqual(solution.trials[-1].decision, "search cutoff")
        self.assertTrue(verify(c, solution.plan))
        # An exact node limit may leave the best heuristic ready for use.
        result = optimize(c, policy=SearchPolicy(exact_nodes=2))
        self.assertEqual(result.status, "LIMIT")
        self.assertEqual(result.lower_bound, 0)
        self.assertEqual(result.plan.total, 2925)

    def test_reject_a_cheaper_forged_and_a_partial_proposal(self):
        c = six_aircraft()
        plan = decode(c, "BACDEF")
        forged = replace(plan, penalties={k: 0 for k in plan.penalties})
        partial = replace(
            plan,
            work=plan.work[:-1],
            blocked={"F": "no placement within horizon"},
            finish={**plan.finish, "F": None},
            penalties={**plan.penalties, "F": None},
        )
        for proposed, why in [
            (forged, "verification failed"),
            (partial, "coverage differs"),
            (decode(c, "FEDCBA"), "more expensive"),
        ]:
            with patch.object(Network, "generate", return_value=proposed):
                result = optimize(c, "delay")
            self.assertEqual(result.trials[-1].decision, why)
            self.assertEqual(result.plan.total, 3600)
            if why == "coverage differs":
                self.assertIsNone(result.trials[-1].delta.covered_change)
                self.assertEqual(result.trials[-1].delta.lost_finish, ("F",))

    def test_no_known_cost_not_a_zero(self):
        c = replace(six_aircraft(), rules={})
        s = optimize(c)
        self.assertIsNone(s.plan.total)
        self.assertIsNone(s.lower_bound)
        self.assertEqual(s.selected, "baseline")
        self.assertTrue(all(t.subtotal is None for t in s.trials))
        self.assertEqual(s.trials[1].decision, "no priced aircraft")

    def test_unknown_method_and_policy(self):
        with self.assertRaises(ValueError):
            optimize(six_aircraft(), "unknown")
        with self.assertRaises(ValueError):
            SearchPolicy(rank_window=18)
