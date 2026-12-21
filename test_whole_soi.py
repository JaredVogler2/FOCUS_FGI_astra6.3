"""Regression checks for manual FGI finish links and explicit concurrency."""

from dataclasses import replace
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from check_finish_links import shift_links
from fleet_cases import interlocked, shared
from fleet_crew import CrewPolicy, Evidence
from fleet_follow import index
from fleet_plan import plan, recommend
from model import Edge, Job, Person, Rule
from planner import solve
from shift_cycle import freeze
from test_plan import pair
from verify import verify
from whole_soi import check_links, check_schedule


def relation(kind="FS", lag=0):
    c = pair()
    roster = c.slots[0].roster | {str(i): Person("work") for i in range(3)}
    return replace(
        c,
        slots=tuple(replace(s, roster=roster) for s in c.slots),
        jobs=c.jobs | {"a2": Job("A", parents=(Edge("a1", kind, lag),))},
    )


class WholeSOI(TestCase):
    def test_signed_fixture_cannot_authorize_early_finish_release(self):
        case = relation("FS", -90)
        research = solve(case)
        starts = {b.key: b.start for b in research.work}
        self.assertEqual(starts["a1"], starts["a2"])
        self.assertTrue(verify(case, research))  # Deliberately broader research domain.
        for build in (plan, recommend):
            with (
                self.subTest(build=build.__name__),
                self.assertRaisesRegex(ValueError, "full predecessor SOI"),
            ):
                build(case, Evidence(case.cutoff, []), CrewPolicy(75))
        with self.assertRaisesRegex(ValueError, "full predecessor SOI"):
            index(case, research, SimpleNamespace(assignments=()))

    def test_check_uses_entire_duration_and_positive_wait_even_if_unsorted(self):
        case = relation("FS", 1)
        schedule = solve(case)
        self.assertTrue(verify(case, schedule))
        self.assertGreater(
            check_schedule(case, replace(schedule, work=schedule.work[::-1])), 0
        )
        end = (
            next(b.start for b in schedule.work if b.key == "a1")
            + case.jobs["a1"].minutes
        )
        for t in (end - 1, end):
            early = [replace(b, start=t) if b.key == "a2" else b for b in schedule.work]
            with self.assertRaisesRegex(ValueError, "before full SOI"):
                check_schedule(case, replace(schedule, work=early))
        without = [b for b in schedule.work if b.key != "a1"]
        with self.assertRaisesRegex(ValueError, "No completed or scheduled"):
            check_schedule(case, replace(schedule, work=without))

    def test_outside_history_must_be_complete_by_the_cutoff(self):
        c = shared({"A": Rule(((0, 1),), "release")})
        key = "outside"
        case = replace(
            c,
            jobs={"A": replace(c.jobs["A"], parents=(Edge(key, "AFTER"),))},
            completed={key: (c.cutoff - 60, c.cutoff)},
        )
        p = solve(case)
        self.assertEqual(check_schedule(case, p), 1)
        with self.assertRaisesRegex(ValueError, "Invalid SOI completion"):
            check_schedule(
                replace(case, completed={key: (c.cutoff - 60, c.cutoff + 1)}), p
            )
        with self.assertRaisesRegex(ValueError, "No completed or scheduled"):
            check_schedule(replace(case, completed={}), p)

    def test_rejects_unexpected_wait_types_and_after_offsets(self):
        for kind, wait in (("FS", False), ("FS", 1.5), ("AFTER", 1), ("AFTER", -1)):
            with (
                self.subTest(kind=kind, wait=wait),
                self.assertRaisesRegex(ValueError, "full predecessor SOI"),
            ):
                check_links(relation(kind, wait))

    def test_explicit_witness_and_parallel_work_remain_valid(self):
        for case in (relation("SAME"), relation("OVERLAP"), interlocked()):
            p = solve(case)
            self.assertTrue(verify(case, p))
            check_schedule(case, p)
            self.assertFalse(p.blocked)

    def test_forecast_cannot_supply_a_missing_firm_predecessor(self):
        c = interlocked()
        proposal = solve(c)
        board = freeze(c, proposal, c.cutoff + 480)
        self.assertGreater(shift_links(c, proposal, board), 0)
        assignments = tuple(a for a in board.assignments if a.job != "B")
        with self.assertRaisesRegex(
            ValueError, "No completed or scheduled predecessor"
        ):
            shift_links(c, proposal, replace(board, assignments=assignments))
        first = board.assignments[0]
        with self.assertRaisesRegex(ValueError, "differs from full booking"):
            shift_links(
                c,
                proposal,
                replace(
                    board,
                    assignments=(
                        replace(first, end=first.end - 1),
                        *board.assignments[1:],
                    ),
                ),
            )

    def test_normalized_entry_checks_both_plans(self):
        c = shared({"A": Rule(((0, 1),), "release")})
        with (
            patch(
                "forward_decision.summary", return_value=({"selected": "baseline"}, {})
            ),
            patch("fleet_plan.check_schedule", wraps=check_schedule) as checked,
        ):
            result = plan(c, Evidence(c.cutoff, []), CrewPolicy(75))
        self.assertTrue(result.publishable)
        self.assertEqual(checked.call_count, 2)
        self.assertIs(checked.call_args_list[0].args[1], result.checked.firm)
        self.assertIs(checked.call_args_list[1].args[1], result.checked.forecast)
