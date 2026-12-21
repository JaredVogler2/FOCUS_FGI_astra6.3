from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fleet_cycle import Budget, origin, check_display, verify_development, publish
from fleet_crew import CrewPolicy, Evidence, prefer
from fleet_intake import Input
from inspection_demo import snapshot
from test_fleet_crew import example, assessments


class CycleTests(unittest.TestCase):
    def test_origin_and_ordinary_reserve(self):
        self.assertEqual(origin(100, 10), 10)
        self.assertEqual(origin(40, 60), 40)
        self.assertEqual(Budget().search_until(10), 745)
        for bad in [
            dict(limit_s=901),
            dict(publication_s=0),
            dict(limit_s=120),
            dict(verify_s=float("nan")),
        ]:
            with self.assertRaises(ValueError):
                Budget(**bad)

    def test_reject_incomplete_or_reordered_displays(self):
        expected = [["SOI", "crew"], ["Other", "worker"]]
        for actual in ([], expected[:1], expected[::-1], [["SOI", ""]]):
            with self.assertRaises(ValueError):
                check_display(
                    lambda path, device: actual, Path("."), "desktop", expected
                )
        with self.assertRaises(ValueError):
            check_display(None, Path("."), "phone", expected)

    def test_forged_training_capacity_cannot_pass(self):
        c, p = example()
        d = prefer(c, p, Evidence(c.cutoff, assessments(c)), CrewPolicy(150))
        self.assertEqual(verify_development(c, d), 1)
        d.crew_choices["A-prep"]["witness"]["start"] += 1
        with self.assertRaises(ValueError):
            verify_development(c, d)

    def test_no_published_board_if_phone_incomplete(self):
        c, p, _ = snapshot(1)
        p = replace(p, crew_choices={})
        sample = Input(c, None, {"normalized": "sim", "assumptions": "demo"})
        from verify import verify_board

        def probe(path, device):
            rows = verify_board(c, p, path.read_bytes(), three_shift=True)
            return rows if device == "desktop" else rows[:-1]

        with TemporaryDirectory() as tmp:
            home = Path(tmp)
            with self.assertRaisesRegex(ValueError, "Incomplete phone"):
                publish(c, p, sample, home, probe, lambda: 10)
            for name in ("lead.html", "dispatch.json", "forecast.json"):
                self.assertFalse((home / name).exists())
