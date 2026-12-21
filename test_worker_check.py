"""Worker checks must fail on missing dependencies, an unproved answer or a partial board."""

from importlib.metadata import PackageNotFoundError
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from migration import worker_check
from fleet_cases import six_aircraft
from fleet_search import optimize


class WorkerCheck(unittest.TestCase):
    def test_packages_explain_hidden_or_wrong_version(self):
        with patch.object(worker_check, "version", side_effect=PackageNotFoundError):
            with self.assertRaisesRegex(ValueError, "scipy missing.*omit -S"):
                worker_check.packages()
        with patch.object(worker_check, "version", return_value="0"):
            with self.assertRaisesRegex(ValueError, "playwright 0"):
                worker_check.packages(board=True)

    def test_cheap_incumbent_alone_does_not_pass(self):
        solution = optimize(six_aircraft(), "restart")
        self.assertEqual(solution.plan.total, 2925)
        for status, bound in [("LIMIT", 2925), ("OPTIMAL", 0)]:
            fake = SimpleNamespace(status=status, lower_bound=bound, plan=solution.plan)
            with patch.object(worker_check, "optimize", return_value=fake):
                with self.assertRaisesRegex(ValueError, "proof unavailable"):
                    worker_check.solver()

    def test_keeps_full_calendar_and_uses_only_one_shift(self):
        from forward_solver import schedule

        received = []

        def trace(case, method, *, calendars, **options):
            future = list(calendars)
            received.append((len(case.slots), sum(map(len, future))))
            return schedule(case, method, calendars=future, **options)

        with patch("forward_solver.schedule", side_effect=trace):
            outcome, _ = worker_check.sample()
        self.assertEqual(received, [(3, 192)])
        self.assertTrue(outcome.publishable)
        self.assertEqual(len(outcome.attempts), 1)

    def test_no_success_on_empty_display(self):
        with self.assertRaisesRegex(ValueError, "Incomplete desktop display"):
            worker_check.board(lambda path, device: [])


if __name__ == "__main__":
    unittest.main()
