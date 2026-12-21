"""Exercise the release-tail bound against exact and physically interleaved work."""

from dataclasses import replace
from itertools import permutations
from random import Random
import unittest

from experiments.coupled import draw
from fleet_cases import interlocked, row, shared, six_aircraft, technician, unit
from fleet_certificate import packing
from fleet_cost import known_subtotal, priced
from fleet_global import global_order, score
from fleet_oracle import candidate, exact
from fleet_order_check import prove
from fleet_suffix import regrid, room, strands, tighten
from model import Booking, Edge, Rule
from verify import verify


def witnessed(rules, assignments, *, people=3, inspectors=2, turns=6):
    """Construct from a legal sequence of seat uses without running dispatch."""
    c = shared(rules, turns=turns)
    roster = {
        **{f"W{i}": technician(f"W{i}", budget=2000) for i in range(people)},
        **{
            f"Q{i}": technician(f"Q{i}", pool="qa", budget=2000)
            for i in range(inspectors)
        },
    }
    slots = tuple(replace(s, roster=roster) for s in c.slots)
    jobs = {}
    bookings = []
    for key, when, names, minutes, parents in assignments:
        jobs[key] = unit(
            key[0],
            minutes=minutes,
            roles=tuple(roster[n].pool for n in names),
            tool="",
            parents=parents,
        )
        bookings.append(Booking(key, slots[when].start, tuple(names)))
    c = replace(
        c,
        slots=slots,
        jobs=jobs,
        rows=tuple(row(a, [k for k in jobs if k[0] == a]) for a in rules),
    )
    p = candidate(c, bookings, {})
    verify(c, p)
    return c, p


def scattered(seed):
    rng = Random(seed)
    rules = {}
    tasks = []
    seen = {}
    for t in range(8):
        for seats, ceiling in [("W", 5), ("Q", 2)]:
            crew = [f"{seats}{i}" for i in range(ceiling)]
            while crew and (not tasks or rng.randrange(8) > 0):
                k = rng.choice("ABCDE")
                if k not in rules:
                    lag = rng.choice([0, 120, 180])
                    rules[k] = Rule(
                        (
                            (0, rng.randrange(24)),
                            (rng.randrange(50, 500), rng.randrange(24)),
                        ),
                        "handoff" if lag else "release",
                        lag,
                    )
                names = (crew.pop(),)
                if crew and rng.randrange(5) == 0:
                    names += (crew.pop(),)
                key = k + str(len(tasks))
                deps = ()
                if k in seen and rng.randrange(5):
                    before, at = seen[k]
                    deps = (
                        Edge(before, rng.choice(("FS", "AFTER")) if at < t else "SAME"),
                    )
                tasks.append((key, t, names, rng.choice([15, 30, 45, 60]), deps))
                seen[k] = key, t
    return witnessed(rules, tasks, people=6, inspectors=3, turns=8)


class TailTests(unittest.TestCase):
    def test_quality_chain_count_forces_four_distinct_endpoints(self):
        tasks = []
        for i in range(4):
            tasks.append((f"Aw{i}", 0, [f"W{i}"], 60, ()))
            tasks.append((f"Aq{i}", i + 1, ["Q0"], 30, (Edge(f"Aw{i}"),)))
        c, p = witnessed({"A": Rule(((0, 1),), "release")}, tasks, people=5)
        first = packing(c, ["A"])
        refined = tighten(c, ["A"])
        self.assertLess(score(first, "A"), p.total)
        self.assertEqual(score(refined, "A"), p.total)
        self.assertEqual(room(c.jobs, "work", {"qa": 1}, 5)[30], (0, 0, 1, 2, 3, 4))

    def test_overlapping_completions_invalidate_naive_separation(self):
        # With two seats per slot, A finishes in the second slot and B
        # in the third. Reserving all of B's final two slots for B would
        # force five work seats into two early slots and overstate cost.
        for price in (1, 100):
            for chain in (False, True):
                c, p = witnessed(
                    {
                        "A": Rule(((0, price),), "release"),
                        "B": Rule(((0, 20),), "release"),
                    },
                    [
                        ("A1", 0, ["W0"], 60, ()),
                        ("A2", 1, ["W0"], 60, (Edge("A1"),) if chain else ()),
                        ("B1", 0, ["W1"], 60, ()),
                        ("B2", 1, ["W1"], 60, (Edge("B1"),)),
                        ("B3", 2, ["W1"], 60, (Edge("B2"),)),
                    ],
                )
                m = tighten(c, priced(p))
                self.assertLessEqual(score(m, "AB"), p.total)
                if chain:
                    self.assertEqual(score(m, "AB"), p.total)

    def test_exact_cases_and_independent_reverse_check(self):
        cases = [
            six_aircraft(),
            interlocked(),
            interlocked(blocked=True),
            *(draw(seed) for seed in range(10, 21)),
        ]
        for c in cases:
            oracle = exact(c)
            self.assertIn(oracle.status, ("OPTIMAL", "EXHAUSTED_WITH_UNKNOWNS"))
            names = priced(oracle.plan)
            base = packing(c, names)
            m = tighten(c, names)
            self.assertLessEqual(
                min(score(m, p) for p in permutations(m.names)), oracle.covered_bound
            )
            slopes = regrid(base, m, [(i - 2) * 31 for i in range(len(base.capacity))])
            solution = global_order(m, m.names, 10, slopes)
            self.assertEqual(solution.status, "RELAXATION_OPTIMAL")
            self.assertGreater(prove(m, solution.order, solution.value, 10, slopes), 0)

    def test_legal_permutations_and_tied_releases(self):
        for seed in range(160):
            c, p = scattered(seed)
            for trade in {r for j in c.jobs.values() for r in j.roles}:
                m = tighten(c, priced(p), trade, width=1 + seed % 9)
                base = packing(c, priced(p), trade)
                for names in (m.names, tuple(reversed(m.names))):
                    order = sorted(names, key=lambda a: p.finish[a] - c.rules[a].lag)
                    self.assertLessEqual(
                        score(m, order), known_subtotal(p), (seed, trade, order)
                    )
                    self.assertGreaterEqual(
                        score(m, order), score(base, order), (seed, trade, order)
                    )

    def test_saved_final_slot_proof_rejects_false_value_or_bad_grid(self):
        from fleet_quality import final_slots

        c = six_aircraft()
        m = packing(c, tuple(c.rules))
        first = dict(order=list("BACDEF"), lower=2925)
        proposal = dict(scale=1, slopes=[0] * len(m.capacity))
        proof = final_slots(c, m.names, m, proposal, first)
        self.assertEqual(proof["lower"], 2925)
        self.assertEqual(proof, final_slots(c, m.names, m, proposal, first, proof))
        with self.assertRaisesRegex(ValueError, "declared value"):
            final_slots(c, m.names, m, proposal, first, dict(proof, lower=2926))
        with self.assertRaisesRegex(ValueError, "intervals"):
            regrid(m, m, [1])

    def test_unsupported_assumptions_are_not_added(self):
        jobs = {"x": unit("A"), "y": unit("A", parents=(Edge("x", "FS", -45),))}
        self.assertEqual(len(list(strands(jobs))), 2)
        jobs["x"] = replace(jobs["x"], parents=(Edge("y"),))
        jobs["y"] = replace(jobs["y"], parents=(Edge("x"),))
        with self.assertRaisesRegex(ValueError, "cycle"):
            list(strands(jobs))
        with self.assertRaisesRegex(ValueError, "window"):
            tighten(six_aircraft(), "ABC", width=0)
