"""Challenge offline certificates with unrelated prices, brute force and the oracle."""

from bisect import bisect_left
from dataclasses import replace
from importlib.util import find_spec
from itertools import permutations
from random import Random
import unittest

from fleet_cases import six_aircraft, reversal, interlocked, shared, technician, unit
from fleet_certificate import packing, certify, Packing
from fleet_cost import priced
from fleet_oracle import exact
from fleet_probe import tiered
from fleet_quality import record
from model import Rule, PenaltyClock


def optimum_of_packing(instance):
    def cost(order):
        price, used = instance.constant, 0
        for i in order:
            used += instance.demand[i]
            price += instance.cost[i][bisect_left(instance.capacity, used)]
        return price

    return min(cost(order) for order in permutations(range(len(instance.names))))


def all_cases():
    yield six_aircraft()
    yield reversal()
    yield reversal(True)
    yield interlocked()
    yield interlocked(blocked=True)
    for seed in (0, 5, 7, 229):
        yield tiered(seed)


class CertificateTests(unittest.TestCase):
    def test_any_integer_prices_are_safe(self):
        rng = Random(651)
        for case in all_cases():
            solution = exact(case)
            self.assertIn(solution.status, ("OPTIMAL", "EXHAUSTED_WITH_UNKNOWNS"))
            m = packing(case, priced(solution.plan))
            oracle = optimum_of_packing(m)
            self.assertLessEqual(oracle, solution.covered_bound)
            for _ in range(10):
                scale = rng.randint(1, 200)
                steps = [scale * rng.randint(-2000, 2000) for _ in m.capacity]
                lower = certify(m, scale, steps)
                self.assertLessEqual(lower, oracle)
                # Adding an affine term to the prefix must cancel exactly.
                self.assertEqual(lower, certify(m, scale, [x + 10**25 for x in steps]))

    def test_irregular_seat_counts_and_nonlinear_costs(self):
        # Allow a compressed aircraft to end inside a time bin.
        # Brute force all relevant orders on an intentionally tiny axis.
        rng = Random(516)
        for _ in range(12):
            m = Packing(
                tuple("ABCDEF"),
                (1, 3, 2, 2, 1, 5),
                (2, 4, 8, 9, 14),
                tuple(
                    tuple(sorted(rng.randrange(200) for _ in range(5)))
                    for _ in range(6)
                ),
                27,
            )
            oracle = optimum_of_packing(m)
            for _ in range(100):
                slopes = [rng.randint(-7000, 7000) for _ in m.capacity]
                self.assertLessEqual(certify(m, 37, slopes), oracle)

    def test_external_booking_activation_and_shift_reset(self):
        # Three people give at most two active, one already on an outside duty.
        case = shared({a: Rule(((0, 2),), "release") for a in "ABCD"})
        roster = {p: technician(p) for p in ("T1", "T2", "T3")}
        windows = tuple(
            replace(
                s,
                roster=roster,
                shift=i // 2,
                external=(("T1", "outside"),) if i == 0 else (),
            )
            for i, s in enumerate(case.slots)
        )
        case = replace(case, slots=windows)
        self.assertEqual(packing(case, "ABCD").capacity, (1, 2, 4))
        linked = replace(windows[0], external=(("T1", "A"),))
        case = replace(case, slots=(linked, *windows[1:]))
        self.assertEqual(packing(case, "ABCD").capacity, (1, 3, 4))

    def test_zero_resource_aircraft_and_incomplete_objective(self):
        case = interlocked(blocked=True)
        only_qa = packing(case, "ABC", trade="quality")
        self.assertEqual(only_qa.names, ("A",))
        self.assertGreater(only_qa.constant, 0)
        self.assertLessEqual(certify(only_qa, 1, [400]), exact(case).covered_bound)
        base = shared({a: Rule(((0, 2),), "release") for a in "AB"})
        jobs = {"A": unit("A", roles=("work", "work")), "B": unit("B")}
        with self.assertRaisesRegex(ValueError, "exceeds optimistic"):
            packing(replace(base, jobs=jobs), "AB")
        model = packing(base, "A")
        receipt = dict(
            scene="demo",
            inputs=dict(normalized="x"),
            known_priced=["A"],
            finishes={"A": 1, "B": None},
            forecast="z",
            subtotal=150,
            penalty=None,
            bound=dict(covered=1),
        )
        answer = record(receipt, model, dict(scale=1, slopes=[0], lower=150))
        self.assertIsNone(answer["full_bound"])
        self.assertEqual(answer["covered_bound"], 150)
        with self.assertRaisesRegex(ValueError, "certificate"):
            record(receipt, model, dict(scale=1, slopes=[0], lower=151))

    def test_no_unknown_tariff_or_fractional_witness(self):
        case = six_aircraft()
        missing = replace(
            case,
            rules={"A": replace(case.rules["A"], clock=PenaltyClock("unconfirmed"))},
        )
        for names in ("A", "B", "", "AA", "Z"):
            with self.subTest(names=names), self.assertRaises(ValueError):
                packing(missing, names)
        with self.assertRaises(ValueError):
            packing(case, "A", "none")
        p = packing(case, "A")
        for scale, slopes in [
            (0, [0]),
            (True, [0]),
            (1, []),
            (11, [0.3]),
            (7, [True]),
            (1, [0, 1]),
        ]:
            with (
                self.subTest(scale=scale, slopes=slopes),
                self.assertRaises(ValueError),
            ):
                certify(p, scale, slopes)

    @unittest.skipUnless(find_spec("scipy"), "LP proposal needs optional SciPy")
    def test_optional_proposals_do_not_establish_their_own_validity(self):
        from fleet_price_lp import propose

        for case in all_cases():
            proof = exact(case)
            p = packing(case, priced(proof.plan))
            witness = propose(p)
            lower = certify(p, witness["scale"], witness["slopes"])
            self.assertEqual(lower, witness["lower"])
            self.assertLessEqual(lower, optimum_of_packing(p))
            if case == six_aircraft():
                self.assertEqual(lower, 2925)
