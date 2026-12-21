"""Guard the global proposal and unchanged feasible incumbent at every exit."""

from dataclasses import replace
from unittest.mock import patch
import unittest

from fleet_cases import six_aircraft, reversal, interlocked
from fleet_cost import compare
from fleet_dispatch import Network, SearchLimit
from fleet_oracle import exact
from fleet_search import SearchPolicy, optimize
from fleet_global import guide
from planner import decode
from verify import verify


class CapacityTests(unittest.TestCase):
    def test_full_pricing_and_unknown_sets(self):
        for c in (
            six_aircraft(),
            reversal(),
            reversal(True),
            interlocked(),
            interlocked(blocked=True),
        ):
            before = optimize(c, policy=SearchPolicy(exact_jobs=0))
            p = optimize(c, "capacity", policy=SearchPolicy(exact_jobs=0))
            check = exact(c)
            self.assertTrue(verify(c, p.plan))
            self.assertEqual(p.status, "VERIFIED")
            delta = compare(before.plan, p.plan)
            self.assertTrue(delta.comparable)
            self.assertLessEqual(delta.covered_change, 0)
            self.assertFalse(delta.newly_blocked)
            orders = [t for t in p.trials if t.decision == "ranking"]
            self.assertEqual([t.name for t in orders], ["order-0", "order-2"])
            self.assertIsNone(orders[1].details["covered_bound"])
            self.assertLessEqual(
                orders[0].details["covered_bound"], check.covered_bound
            )
            self.assertEqual(p.plan.total, check.lower_bound)
            if p.plan.total is None:
                self.assertIsNone(p.lower_bound)
                self.assertEqual(orders[0].details["covered_names"], ("A", "B", "C"))
                self.assertEqual(orders[0].details["order"][-1], "D")
            else:
                self.assertLessEqual(p.lower_bound, p.plan.total)
            self.assertEqual(
                [replace(t, seconds=0) for t in before.trials],
                [replace(t, seconds=0) for t in p.trials[: len(before.trials)]],
            )

    def test_zero_known_prices_and_proof_scope(self):
        c = replace(six_aircraft(), rules={})
        solution = optimize(c, "capacity")
        self.assertIsNone(solution.plan.total)
        self.assertIsNone(solution.lower_bound)
        self.assertIn("outside ordering model", [t.decision for t in solution.trials])
        self.assertTrue(verify(c, solution.plan))
        for config in [
            dict(capacity_nodes=0),
            dict(capacity_offsets=(1, 2)),
            dict(capacity_offsets=(0, 0)),
            dict(capacity_offsets=(0, -2)),
        ]:
            with self.assertRaises(ValueError):
                SearchPolicy(**config)

    def test_limit_during_additional_search_keeps_verified_plan(self):
        c = six_aircraft()
        watch = []
        with patch("fleet_search.guide", side_effect=SearchLimit):
            p = optimize(c, "capacity", on_verified=lambda k, r: watch.append(r))
        self.assertEqual(p.status, "LIMIT")
        self.assertEqual(p.selected, "delay")
        self.assertEqual(p.plan.total, 2925)
        self.assertTrue(all(verify(c, t) for t in watch))
        self.assertIs(watch[-1], p.plan)

        def limited(*args, **kwargs):
            return replace(guide(*args, **kwargs), status="LIMIT")

        with patch("fleet_search.guide", side_effect=limited):
            p = optimize(c, "capacity", policy=SearchPolicy(exact_jobs=0))
        self.assertEqual(p.status, "LIMIT")
        self.assertTrue(verify(c, p.plan))

    def test_invalid_global_proposal_cannot_remove_incumbent(self):
        c = six_aircraft()
        real = Network.generate
        p = decode(c, "BACDEF")
        invalid = replace(p, penalties={k: 0 for k in p.penalties})

        def fake(network, sequence, *, mode, conserve, deadline):
            if mode == "scarce" and sequence[0] == "F":
                return invalid
            return real(
                network, sequence, mode=mode, conserve=conserve, deadline=deadline
            )

        def reversed_order(*args, **kwargs):
            return replace(guide(*args, **kwargs), order=tuple("FEDCBA"))

        with (
            patch("fleet_search.guide", side_effect=reversed_order),
            patch.object(Network, "generate", fake),
        ):
            result = optimize(c, "capacity", policy=SearchPolicy(exact_jobs=0))
        self.assertIn("verification failed", [t.decision for t in result.trials])
        self.assertTrue(verify(c, result.plan))
        self.assertEqual(result.plan.total, 2925)
