"""The stronger optional interval propagation must preserve legal schedules."""

from collections import Counter
from importlib.util import find_spec
from itertools import product
from random import Random
from unittest import TestCase, skipUnless
from unittest.mock import patch

from experiments.propagation import Tight, exclusions
from fleet_deadlines import bands_fit


class TightTests(TestCase):
    def test_no_real_placement_cut_by_a_saturated_band(self):
        rng = Random(39204)
        removed = 0
        legal = 0
        for _ in range(720):
            n = rng.randint(1, 6)
            count = rng.randint(1, 6)
            domain = [
                tuple(j for j in range(n) if rng.randrange(2)) or (rng.randrange(n),)
                for _ in range(count)
            ]
            load = [rng.randint(1, 2) for _ in range(count)]
            capacity = [rng.randint(0, 3) for _ in range(n)]
            bands = [(min(d), max(d), v) for d, v in zip(domain, load, strict=True)]
            masks = exclusions(capacity, bands)
            self.assertEqual(masks is not None, bands_fit(capacity, bands))
            if masks is not None:
                suffix, prefix = masks
                removed += sum(
                    bool((suffix[min(d)] | prefix[max(d)]) & (1 << t))
                    for d in domain
                    for t in d
                )
            for starts in product(*domain):
                use = Counter()
                for t, seats in zip(starts, load, strict=True):
                    use[t] += seats
                if any(use[j] > capacity[j] for j in range(n)):
                    continue
                legal += 1
                self.assertIsNotNone(masks)
                for d, t in zip(domain, starts, strict=True):
                    self.assertFalse((suffix[min(d)] | prefix[max(d)]) & (1 << t))
        self.assertGreater(removed, 0)
        self.assertGreater(legal, 1000)

    @skipUnless(find_spec("scipy"), "Window comparison needs SciPy")
    def test_restricted_optima_and_move_count_preserved_by_tightening(self):
        from test_fleet_deadlines import CompareModels

        with patch("fleet_deadlines.Limits", Tight):
            CompareModels().test_same_economics_and_number_of_shifted_jobs()

    @skipUnless(find_spec("scipy"), "Domain comparison needs SciPy")
    def test_integral_price_choice_with_the_whole_surviving_domain(self):
        from test_fleet_deadlines import CompareModels
        from experiments.propagation import Envelope

        with patch("fleet_deadlines.Limits", Envelope):
            CompareModels().test_same_economics_and_number_of_shifted_jobs()

    def test_union_fallback_always_includes_the_original_domains(self):
        from experiments.propagation import unions

        self.assertEqual(unions([1, 2, 4, 1], 7), list(range(1, 8)))
        self.assertEqual(unions([1, 2, 4, 1], 3), [1, 2, 4])
