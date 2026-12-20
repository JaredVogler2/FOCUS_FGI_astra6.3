import json
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmark import board, changes, cycle, restore, serialize
from planner import solve
from refresh import InvalidCache, Store
from replay import example
from verify import verify
from workload import capture, digest, encode


class Pipeline(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        capture(self.root, 300)

    def test_verified_reuse(self):
        store = Store()
        store.pull(self.root, "initial", "reuse")
        for scene, expected in [
            ("quiet", 29),
            ("busy", 0),
            ("late", 28),
            ("removal", 0),
        ]:
            c, fetched, reused = store.pull(self.root, scene, "reuse")
            self.assertEqual(reused, expected)
            fresh, _, _ = Store().pull(self.root, scene, "full")
            self.assertEqual(c, fresh)
            if scene == "late":
                self.assertIn("late stop", c.rows[1].active_constraints)
                self.assertEqual(str(c.rows[2].scheduled_date), "2030-12-24")
            if scene == "removal":
                self.assertFalse(any(r.active_constraints for r in c.rows))
                self.assertEqual(fetched, 2)

    def test_cache_corruption_and_clock(self):
        store = Store()
        store.pull(self.root, "initial", "reuse")
        e = store.entries["A28"]
        store.entries["A28"] = replace(e, row=replace(e.row, status="pre_gate"))
        with self.assertRaises(InvalidCache):
            store.pull(self.root, "quiet", "reuse")
        row, _ = cycle(
            self.root, self.root / "out", store, "reuse", "quiet", None, cut_clock=-901
        )
        self.assertTrue(row["fallback"])
        self.assertFalse(row["within_900s"])
        ref, _ = cycle(self.root, self.root / "ref", Store(), "full", "quiet", None)
        for k in ["board", "forecast", "source"]:
            self.assertEqual(row[k], ref[k])

    def test_bad_source(self):
        _, manifest = json.loads((self.root / "initial").read_bytes())
        (self.root / manifest["A01"]).write_bytes(b"[]")
        with self.assertRaisesRegex(ValueError, "source hash"):
            Store().pull(self.root, "initial", "full")

    def test_visibility_boundary(self):
        cut, manifest = json.loads((self.root / "initial").read_bytes())
        raw = json.loads((self.root / manifest["A03"]).read_bytes())
        raw[1].append([cut + 1, 999999, "add_constraint", "future"])
        blob = encode(raw)
        manifest["A03"] = digest(blob)
        (self.root / digest(blob)).write_bytes(blob)
        store = Store()
        for offset in [0, 1]:
            (self.root / "changed").write_bytes(encode([cut + offset, manifest]))
            case, _, reused = store.pull(self.root, "changed", "reuse")
            self.assertEqual(bool(case.rows[3].active_constraints), bool(offset))
        self.assertEqual(reused, 29)

    def test_readback(self):
        c = example(0)
        p = solve(c)
        q = restore(serialize(p))
        self.assertEqual(p, q)
        verify(c, q)
        self.assertEqual(board(c, p), board(c, q))
        self.assertNotIn(b"<td>b</td>", board(c, p))
        q.work.pop()
        with self.assertRaisesRegex(ValueError, "census"):
            verify(c, q)

    def test_churn(self):
        p = solve(example(0))
        a, b, c = p.work
        self.assertEqual(
            changes([a, b], [a, replace(b, start=0), c]),
            dict(kept=1, changed=1, removed=0, added=1),
        )

    def test_independent_projection(self):
        from verify import verify_board

        c = example(0)
        p = solve(c)
        html = board(c, p)
        verify_board(c, p, html)
        for wrong in [
            html.replace(b"one (work)", b"other (work)"),
            html.replace(b"<td>a1</td>", b"<td>done</td>"),
        ]:
            with self.assertRaisesRegex(ValueError, "board projection"):
                verify_board(c, p, wrong)

    def test_reference_claims(self):
        from audit_report import audit

        path = Path(__file__).parent / "evidence" / "reference.json"
        report = json.loads(path.read_bytes())
        self.assertLessEqual(audit(report), 900)
        for field, value in [
            ("forecast", "truncated"),
            ("verified", False),
            ("board_s", 901),
            ("covered", 30),
            ("reused", 0),
            ("penalty", 0),
        ]:
            damaged = json.loads(path.read_bytes())
            row = next(
                r
                for r in damaged["rows"]
                if r["mode"] == "reuse" and r["scene"] == "quiet"
            )
            row[field] = value
            with self.assertRaises(ValueError):
                audit(damaged)
        report["rows"].pop()
        with self.assertRaisesRegex(ValueError, "dimensions"):
            audit(report)

    def test_partial_or_reordered_browser_output_cannot_pass(self):
        from workload import Calendar
        from xml.etree.ElementTree import fromstring

        clock = Calendar.THREE_SHIFT
        capture(self.root, 300, clock)
        for bad in ("desktop", "phone", "none"):
            seen = []

            def display(path, view):
                seen.append(view)
                page = path.read_bytes()
                cells = fromstring(
                    page[page.index(b"<tbody>") : page.index(b"</tbody>") + 8]
                )
                rows = [[x.text or "" for x in row] for row in cells]
                if view == bad:
                    return rows[:-1] if view == "desktop" else rows[::-1]
                return rows

            args = (self.root, self.root / bad, Store(clock), "full", "initial", None)
            if bad == "none":
                row, _ = cycle(*args, cut_clock=-901, probe=display)
                self.assertEqual(row["rendered"]["verified_rows"], row["next_shift"])
                self.assertEqual(seen, ["desktop", "phone"])
                self.assertGreaterEqual(row["file_s"], 901)
                self.assertLessEqual(row["desktop_s"], row["board_s"])
                self.assertLessEqual(row["board_s"], row["forecast_s"])
            else:
                with self.assertRaisesRegex(ValueError, bad + " display incomplete"):
                    cycle(*args, probe=display)
                self.assertFalse((self.root / bad / "forecast.json").exists())

    def test_display_deadline_includes_wait_and_fallback(self):
        """Boundary tests with a controlled clock, independent of host performance."""
        from unittest.mock import patch
        from workload import Calendar
        from xml.etree.ElementTree import fromstring

        clock = Calendar.THREE_SHIFT
        capture(self.root, 300, clock)

        def complete(path, view):
            data = path.read_bytes()
            body = data[data.index(b"<tbody>") : data.index(b"</tbody>") + 8]
            return [[cell.text or "" for cell in row] for row in fromstring(body)]

        for i, (cutoff, finished, expected, passed) in enumerate(
            [
                (900, 1800, 900, True),
                (900, 1800.001, 900.001, False),
                (1100, 1900.001, 900.001, False),
            ]
        ):
            store = Store(clock)
            store.pull(self.root, "initial", "reuse")
            entry = store.entries["A28"]
            store.entries["A28"] = replace(entry, row=replace(entry.row, open_jobs=()))
            # First pull, normalized data, verified file, desktop, phone, forecast.
            times = [1000, 1010, 1020, 1050, finished, 2001]
            with patch("benchmark.perf_counter", side_effect=times):
                row, _ = cycle(
                    self.root,
                    self.root / str(i),
                    store,
                    "reuse",
                    "quiet",
                    None,
                    cut_clock=cutoff,
                    probe=complete,
                )
            self.assertTrue(row["ordinary"] and row["fallback"])
            self.assertEqual(row["pull_s"], 1010 - min(1000, cutoff))
            self.assertLess(row["desktop_s"], 900)
            self.assertEqual(row["board_s"], expected)
            self.assertEqual(row["within_900s"], passed)
            self.assertGreater(row["forecast_s"], 900)
