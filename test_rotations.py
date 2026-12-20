"""Three disjoint shift rosters, physical cutoff, credit and release evidence."""

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from benchmark import board, lead
from experience import verify_schedule_priority
from experience_benchmark import capture_labor, load_labor
from planner import solve
from refresh import Store
from verify import verify, verify_board
from workload import Calendar, capture, protected


class Rotations(unittest.TestCase):
    def test_adjacent_rosters(self):
        with TemporaryDirectory() as temp:
            home = Path(temp)
            cal = Calendar.THREE_SHIFT
            size = 3000
            capture(home, size, cal)
            labor = capture_labor(home, size, cal)
            store = Store(cal)
            rosters = []
            for i, name in enumerate(("initial", "quiet", "busy", "late")):
                pins = protected(size, i, cal)
                c, _, _ = store.pull(home, name, "reuse", pins)
                full, _, _ = Store(cal).pull(home, name, "full", pins)
                self.assertEqual(c, full)
                c, h = load_labor(home, c, labor)
                self.assertEqual(c.cutoff, cal.first + i * 480)
                self.assertTrue(all(t <= c.cutoff for _, t in c.completed.values()))
                if i:
                    for b in protected(size, i - 1, cal):
                        self.assertEqual(c.completed[b.key], (b.start, b.start + 90))
                active = c.slots[0].roster
                rosters.append(set(active))
                if i < 3:
                    for prev in rosters[:-1]:
                        self.assertFalse(prev.intersection(active))
                else:
                    self.assertEqual(rosters[0], rosters[-1])
                if i != 1:
                    continue
                original = solve(c)
                plan = solve(c, experience=h)
                verify_schedule_priority(c, original, plan)
                for b in lead(c, plan):
                    self.assertIn(b.start - c.cutoff, {15, 165, 330})
                    self.assertTrue(set(b.crew) <= set(active))
                    self.assertTrue(all(active[x].bemsid for x in b.crew))
                html = board(c, plan, cal)
                expected = b"Credited 2031-01-02"
                self.assertIn(expected, html)
                self.assertIn(b"Shift 3", html)
                self.assertIn(b"2031-01-01 22:00", html)
                self.assertIn(b"2031-01-02 06:00", html)
                verify_board(c, plan, html, three_shift=True)
                for wrong in (
                    html.replace(expected, b"Credited 2031-01-01"),
                    html.replace(b"Shift 3", b"Shift 2"),
                    html.replace(b"2031-01-02 06:00", b"2031-01-02 05:30"),
                ):
                    with self.assertRaises(ValueError):
                        verify_board(c, plan, wrong, three_shift=True)
                b = next(
                    row
                    for row in lead(c, plan)
                    if row not in pins and row.crew and len(row.crew) == 1
                )
                bad = [
                    replace(x, crew=("P003",)) if x.key == b.key else x
                    for x in plan.work
                ]
                with self.assertRaises(ValueError):
                    verify(c, replace(plan, work=bad))
