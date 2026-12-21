"""Only exact physical inputs can accelerate read-only dependency evidence."""

import gzip
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from fleet_intake import read
from fleet_source import capture, CAL, ZONE
from refresh import Store
from replay_graph import (
    cached,
    encode_source,
    load_graph,
    verify_facts,
    loaded,
    file_for,
)


class ProjectionTests(TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "input"
            raw = capture(root, 9000, "heldout")
            cls.sample = read(root, Store(CAL, zone=ZONE), "late", raw, "full")
        cls.stream = encode_source(cls.sample)
        cls.signature = cls.sample.report["normalized"]

    def test_selected_graph_matches_all_jobs_and_held_facts(self):
        c = self.sample.case
        g = load_graph(self.stream, self.signature)
        self.assertGreater(len(verify_facts(c, g)), 1)
        self.assertFalse(hasattr(g, "slots"))
        self.assertEqual(set(c.jobs), set(g.jobs))
        self.assertTrue(any(r.status == "pre_gate" and r.open_jobs for r in g.rows))
        self.assertTrue(any(r.status == "unknown_date" and r.open_jobs for r in g.rows))
        self.assertTrue(any(r.active_constraints for r in g.rows))
        self.assertEqual(c.completed, g.completed)
        self.assertGreater(len(g.inspections.activities), 0)

    def test_training_reconstructs_the_physical_people_calendars_and_locks(self):
        from fleet_training import physical_roster

        c = self.sample.case
        with TemporaryDirectory() as tmp:
            file = Path(tmp) / "late.jsonl.gz"
            file.write_bytes(gzip.compress(self.stream))
            for n in (1, 3, 21):
                slots, locks = physical_roster(file, self.signature, c.cutoff, n)
                self.assertEqual(locks, c.locks)
                self.assertEqual(slots, tuple(s for s in c.slots if s.shift < n))
            with self.assertRaisesRegex(ValueError, "cutoff"):
                physical_roster(file, self.signature, c.cutoff + 480, 1)
            file.write_bytes(gzip.compress(self.stream + b" "))
            with self.assertRaisesRegex(ValueError, "Wrong training"):
                physical_roster(file, self.signature, c.cutoff, 1)

    def test_tampering_with_unused_tail_or_dependency_invalidates_all(self):
        with self.assertRaisesRegex(ValueError, "Wrong network source"):
            load_graph(self.stream + b" ", self.signature)
        bad = self.stream.replace(b"A13-0141", b"A13-0142")
        self.assertNotEqual(bad, self.stream)
        with self.assertRaisesRegex(ValueError, "Wrong network source"):
            load_graph(bad, self.signature)
        with self.assertRaisesRegex(ValueError, "Wrong network source"):
            load_graph(self.stream, "0" * 64)
        graph = load_graph(self.stream, self.signature)
        wrong = deepcopy(graph.jobs)
        wrong["A13-0141"] = replace(wrong["A13-0141"], minutes=1)
        with self.assertRaisesRegex(ValueError, "Graph facts differ"):
            verify_facts(self.sample.case, replace(graph, jobs=wrong))

    def test_damaged_graph_rebuilds_and_never_returns_unchecked_data(self):
        from fleet_follow import _context

        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "job-network"
            folder.mkdir()
            target = file_for(folder, "late")
            target.write_bytes(b"bad gzip")
            frozen = object()

            class Desk:
                home = Path(tmp) / "fleet-artifacts"

                def row(desk, scene):
                    return dict(inputs=dict(normalized=self.signature))

            desk = Desk()
            with self.assertLogs("replay_graph", level="WARNING"):
                self.assertIsNone(cached(desk, "late", frozen))
            with (
                patch("fleet_follow.opening", return_value=frozen),
                patch(
                    "fleet_follow.from_source",
                    side_effect=ValueError("fallback refused"),
                ) as build,
                self.assertLogs("replay_graph", level="WARNING"),
            ):
                with self.assertRaisesRegex(ValueError, "fallback refused"):
                    _context(desk, "late")
                build.assert_called_once_with(desk, "late", frozen)
            import gzip

            target.write_bytes(gzip.compress(self.stream, mtime=0))
            checked = loaded(target, self.signature)
            self.assertTrue(checked.jobs)
            with self.assertRaises(ValueError):
                loaded(target, "1" * 64)
            loaded.cache_clear()

    def test_no_network_substitution_with_different_evidence_or_cutoff(self):
        import gzip
        from replay_graph import restore_graph

        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "job-network"
            folder.mkdir()
            file_for(folder, "late").write_bytes(gzip.compress(self.stream, mtime=0))
            model = SimpleNamespace(
                home=Path(tmp) / "fleet-artifacts",
                row=lambda scene: dict(inputs=dict(normalized=self.signature)),
            )
            with self.assertRaisesRegex(ValueError, "Different graph time"):
                restore_graph(
                    model, "late", SimpleNamespace(source=SimpleNamespace(at=0))
                )
            with self.assertRaises(ValueError):
                file_for(folder, "../busy")
            loaded.cache_clear()
