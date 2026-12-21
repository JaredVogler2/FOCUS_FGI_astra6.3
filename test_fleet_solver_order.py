"""Start both optional solvers in either order in an otherwise fresh process."""

from importlib.util import find_spec
from pathlib import Path
import subprocess
import sys
import unittest


@unittest.skipUnless(find_spec("scipy"), "Optional SciPy solvers")
class ProcessOrderTests(unittest.TestCase):
    def test_shared_solver_initialization(self):
        # A second call in a process already initialized by other unit tests
        # does not test what happens on the first invocation of either solver.
        lp = "test_fleet_certificate.CertificateTests.test_optional_proposals_do_not_establish_their_own_validity"
        milp = "test_fleet_neighborhood.WindowTests.test_global_six_and_reversals"
        for first, second in ((lp, milp), (milp, lp)):
            with self.subTest(first=first):
                result = subprocess.run(
                    [sys.executable, "-m", "unittest", "-q", first, second],
                    cwd=Path(__file__).resolve().parent,
                    capture_output=True,
                    text=True,
                    timeout=120,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
