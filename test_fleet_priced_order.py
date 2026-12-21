"""Check the global order relaxation without depending on a numerical solver."""

from itertools import permutations
from random import Random
import unittest

from experiments.priced_order import global_order, score
from fleet_certificate import Packing, certify
from fleet_dispatch import SearchLimit


class GlobalOrderTests(unittest.TestCase):
    def test_against_all_orders_and_adversarial_prices(self):
        rng = Random(7601)
        for n in range(1, 8):
            for run in range(4):
                names = tuple(chr(65 + i) for i in range(n))
                demand = tuple(rng.randrange(1, 8) for _ in names)
                total = sum(demand)
                capacity = tuple(
                    sorted(set([rng.randint(1, total) for _ in range(7)] + [total]))
                )
                weights = tuple(
                    tuple(sorted(rng.randrange(0, 190) for _ in capacity))
                    for _ in demand
                )
                model = Packing(names, demand, capacity, weights, rng.randrange(200))
                actual = min(score(model, p) for p in permutations(names))
                slopes = [rng.randrange(-1500, 1500) for _ in capacity]
                scale = rng.randint(1, 10)
                if run == 0:
                    slopes = [0] * len(capacity)
                if run == 1:
                    slopes = [x * 10**35 for x in slopes]
                with self.subTest(n=n, run=run):
                    guarantee = certify(model, scale, slopes)
                    for budget in (0, 2, 2000):
                        opt = global_order(model, names, scale, slopes, budget=budget)
                        self.assertEqual(sorted(opt.order), list(names))
                        self.assertEqual(score(model, opt.order), opt.value)
                        self.assertLessEqual(opt.bound, actual)
                        self.assertGreaterEqual(opt.bound, guarantee)
                        self.assertGreaterEqual(opt.value, actual)
                        if opt.status == "RELAXATION_OPTIMAL" or budget == 2000:
                            self.assertEqual(opt.value, actual)
                            self.assertEqual(opt.bound, actual)
                            self.assertEqual(opt.status, "RELAXATION_OPTIMAL")
                        else:
                            self.assertEqual(opt.status, "LIMIT")
                            self.assertEqual(opt.expanded, budget)

    def test_long_moves_and_limit(self):
        names = tuple("ABCDEFGHIJK")
        n = len(names)
        model = Packing(
            names,
            (1,) * n,
            tuple(range(1, n + 1)),
            tuple(tuple(w * t for t in range(1, n + 1)) for w in range(1, n + 1)),
            42,
        )
        best = tuple(reversed(names))
        interrupted = global_order(model, names, 1, [0] * n, budget=2)
        self.assertEqual(interrupted.status, "LIMIT")
        self.assertLessEqual(interrupted.bound, score(model, best))
        actual = global_order(model, names, 1, [0] * n)
        self.assertEqual(actual.order, best)
        self.assertEqual(actual.value, score(model, best))
        with self.assertRaises(ValueError):
            global_order(model, best[:-1], 1, [0] * n)
        with self.assertRaises(ValueError):
            global_order(model, best, 1, [0] * (n + 1))
        with self.assertRaises(SearchLimit):
            global_order(model, best, 1, [0] * n, deadline=0)

    def test_current_cutoff_prices_and_unrestricted_ranking(self):
        from fleet_global import compress, guide, capacity_prices, ranking_model
        from fleet_cases import six_aircraft, interlocked
        from fleet_baseline import baseline
        from fleet_dispatch import Network
        from fleet_cost import priced

        for c in (six_aircraft(), interlocked(blocked=True)):
            good = baseline(c)
            n = Network(c)
            name, model = compress(n, priced(good))
            self.assertIsNotNone(name)
            self.assertEqual(capacity_prices(model), capacity_prices(model))
            for slots in (0, 2, 4):
                m = ranking_model(model, slots)
                proof = guide(model, model.names, slots, budget=10000)
                self.assertEqual(proof.status, "RELAXATION_OPTIMAL")
                self.assertEqual(
                    proof.value, min(score(m, p) for p in permutations(model.names))
                )
                self.assertEqual(proof.value, proof.bound)
                if slots == 0:
                    self.assertLessEqual(
                        proof.bound,
                        sum(x for x in good.penalties.values() if x is not None),
                    )
            with self.assertRaises(SearchLimit):
                capacity_prices(model, deadline=0)
            with self.assertRaises(ValueError):
                capacity_prices(model, rounds=0)
            with self.assertRaises(ValueError):
                ranking_model(model, -1)
            self.assertEqual(compress(n, set()), (None, None))
