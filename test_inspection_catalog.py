"""The same external SOI can occur on many aircraft. A similar name is a different job."""

from dataclasses import replace
import unittest

from inspection_catalog import bind_baselines
from inspection_demo import families, history, raw_case
from inspection_events import Fact, Link, replay
from inspections import prepare
from model import Job
from planner import solve
from verify import verify


def profile(link):
    qa = Job(link.aircraft, 45, ("qa",))
    tag = Job(link.aircraft, 60, rework=True)
    return qa, tag, qa


class Catalog(unittest.TestCase):
    def test_exact_allowlist_and_distinct_lines(self):
        allowed = {f"CHECK-{i:02}": 30 for i in range(1, 10)}
        source = [
            (f"{line}/{soi}", Link(a, line, soi))
            for a, line in [("AA", "0001"), ("AA", "0002"), ("BB", "0003")]
            for soi in [
                *allowed,
                "CHECK-00",
                "CHECK-10",
                "CHECK-1",
                "check-01",
                "CHECK-01-A",
                "CHECK-01 ",
            ]
        ]
        specs = bind_baselines(source, allowed, profile)
        self.assertEqual(len(specs), 27)
        self.assertEqual({s.link.soi for s in specs}, set(allowed))
        self.assertEqual(sum(s.expected for s in specs), 810)
        self.assertEqual(specs, bind_baselines(reversed(source), allowed, profile))
        first = specs[0]
        events = [
            Fact("start", first.link, "started", 1, 1),
            Fact("signoff", first.link, "inspection_complete", 2, 2),
        ]
        states = replay(specs, events, 2)
        self.assertTrue(states[first.key].can_validate)
        self.assertEqual(sum(s.remaining for s in states.values()), 780)
        self.assertEqual(states["0002/CHECK-01"].remaining, 30)
        self.assertEqual(states["0003/CHECK-01"].remaining, 30)
        wrong = replace(events[1], link=replace(first.link, line_number="1"))
        with self.assertRaisesRegex(ValueError, "Unresolved"):
            replay(specs, [events[0], wrong], 2)

    def test_unique_source_identity_and_configured_demand(self):
        a = Link("AA", "0001", "A")
        b = Link("AA", "0002", "A")
        for records in [[("x", a), ("y", a)], [("x", a), ("x", b)]]:
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                bind_baselines(records, {"A": 30}, profile)
        for invalid in [True, -1, 2.5, None]:
            with self.assertRaisesRegex(ValueError, "catalog"):
                bind_baselines([], {"A": invalid}, profile)
        with self.assertRaisesRegex(ValueError, "aircraft"):
            bind_baselines(
                [("x", a)],
                {"A": 30},
                lambda link: profile(replace(link, aircraft="BB")),
            )
        self.assertEqual(bind_baselines([("x", a)], {"B": 30}, profile), ())
        specs = bind_baselines(
            [("x", a), ("y", replace(b, soi="B"))], {"A": 0, "B": 25}, profile
        )
        self.assertEqual([s.expected for s in specs], [0, 25])

    def test_real_plan_and_frozen_history_do_not_depend_on_mapping_order(self):
        case, _ = raw_case(1)
        specs = families()
        by_link = {s.link: s for s in specs}

        def source_profile(link):
            s = by_link[link]
            return s.opening, s.estimate, s.validation

        bound = bind_baselines(
            [(s.key, s.link) for s in reversed(specs)],
            {s.link.soi: s.expected for s in specs},
            source_profile,
        )
        expected = prepare(case, specs, history())
        c = prepare(case, bound, reversed(history()))
        self.assertEqual(expected, c)
        proposal = solve(c)
        self.assertTrue(verify(expected, proposal))
        self.assertEqual(proposal.blocked["CI-01-012"], "parts")
