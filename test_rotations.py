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


class ReferenceEvidence(unittest.TestCase):
    def test_complete_displays_serve_the_same_three_shift_schedule(self):
        import json
        from audit_report import audit
        from copy import deepcopy

        root = Path(__file__).parent / "evidence"
        staffed = json.loads((root / "rotation-crew.json").read_bytes())
        rendered = json.loads((root / "render-verified.json").read_bytes())
        self.assertLessEqual(audit(rendered), 900)
        times = {"pull_s", "board_s", "forecast_s"}
        for before, after in zip(staffed["rows"], rendered["rows"], strict=True):
            for k in before.keys() - times:
                self.assertEqual(before[k], after[k], k)
            self.assertEqual(after["rendered"]["verified_rows"], 365)
        for field, damaged, reason in (
            ("verified_rows", 364, "partial display"),
            ("phone", 1440, "partial display"),
            ("cells", "", "partial display"),
            ("file_s", 0, "render clock"),
            ("desktop_s", 901, "render clock"),
        ):
            # Challenge all three paths at once. Matched outputs alone cannot pass.
            bad = deepcopy(rendered)
            for r in bad["rows"]:
                if r["scene"] == "quiet":
                    target = r if field.endswith("_s") else r["rendered"]
                    target[field] = damaged
            with self.assertRaisesRegex(ValueError, reason):
                audit(bad)

    def test_three_shift_control_and_staffing_evidence(self):
        import json
        from audit_report import audit
        from copy import deepcopy

        root = Path(__file__).parent / "evidence"

        def read(name):
            return json.loads((root / ("rotation-" + name + ".json")).read_bytes())

        control, staffed = read("control"), read("crew")
        results = {r["scene"]: r for r in read("comparison")}
        for report in (control, staffed):
            self.assertLessEqual(audit(report), 900)
            row = report["rows"][0]
            self.assertEqual(
                (row["penalty"], row["count_first_penalty"]), (4828185, 6130275)
            )
            self.assertEqual(
                (row["next_shift"], row["shift"]["peak_credited_day"]), (365, 1157)
            )
            for key, value in (
                ("credit_date", "2031-01-01"),
                ("opening", "2031-01-02T22:00+00:00"),
                ("shift_number", 1),
            ):
                bad = deepcopy(report)
                for r in bad["rows"]:
                    if r["scene"] == "quiet":
                        r["shift"][key] = value
                with self.assertRaisesRegex(ValueError, "attribution"):
                    audit(bad)
        for a, b in zip(control["rows"], staffed["rows"], strict=True):
            r = results[b["scene"]]
            self.assertEqual(b["experience"]["transactions"], 71265)
            self.assertEqual(b["experience"]["changed"], r["crew_changes"])
            self.assertEqual(r["compared"], b["planned"])
            self.assertTrue(
                all(
                    r[k] == 0
                    for k in (
                        "slot_changes",
                        "finish_changes",
                        "penalty_changes",
                        "protected_changes",
                    )
                )
            )
            for key in (
                "source",
                "decisions",
                "open",
                "penalty",
                "covered",
                "planned",
                "shift",
            ):
                self.assertEqual(a[key], b[key])
        rows = read("closures")
        self.assertEqual([x["shift_number"] for x in rows], [2, 3, 1, 2, 3, 1])
        for i, r in enumerate(rows):
            receipt = next(
                x
                for x in staffed["rows"]
                if x["scene"] == r["previous_scene"] and x["mode"] == "full"
            )
            self.assertEqual(r["credit_date"], receipt["shift"]["credit_date"])
            self.assertEqual(r["board"], receipt["board"])
            self.assertEqual(
                (r["protected_earned"], r["planned"], r["planned_minutes"]),
                (8, 365, 33210),
            )
            if i:
                self.assertEqual(rows[i - 1]["next_plan_id"], r["plan_id"])
