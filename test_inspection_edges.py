"""Customer inspection boundaries that must hold across corrections and line-specific joins."""

from dataclasses import replace
import json
import unittest

from benchmark import board
from inspection_demo import AIRCRAFT, LINE, families, history, raw_case
from inspection_events import Fact, Link, replay
from inspections import prepare
from model import Edge, Job
from planner import solve
from shift_cycle import freeze, restore
from verify import verify, verify_board
from workload import Calendar


class InspectionEdges(unittest.TestCase):
    def test_explicit_inspection_complete_and_revision_moved_into_future(self):
        s = families()[0]
        rows = [
            Fact("open", s.link, "started", 1, 1),
            Fact("signoff", s.link, "inspection_complete", 3, 3),
            Fact("signoff", s.link, "inspection_complete", 10, 6),
        ]

        def result(t):
            return replay([s], reversed(rows), t)[s.key]

        self.assertEqual(result(2).remaining, 30)
        self.assertTrue(result(3).can_validate)
        self.assertTrue(result(5).can_validate)
        self.assertFalse(result(6).can_validate)
        self.assertEqual(result(9).remaining, 30)
        self.assertEqual(result(10).writeup, 10)
        self.assertTrue(result(10).can_validate)

    def test_correction_to_earlier_writeup_withholds_gate(self):
        s = families()[0]
        rows = [
            Fact("open", s.link, "started", 1, 1),
            Fact("sign", s.link, "writeup_complete", 2, 2),
            Fact("sign", s.link, "writeup_complete", 6, 4),
        ]
        self.assertTrue(replay([s], rows, 3)[s.key].can_validate)
        self.assertFalse(replay([s], rows, 4)[s.key].can_validate)
        self.assertTrue(replay([s], rows, 6)[s.key].can_validate)

    def test_estimates_honor_baseline_stops_after_start(self):
        source, _ = raw_case(1)
        s = families()[0]
        events = [Fact("begin", s.link, "started", 1, 1)]
        for change, reason in [
            (dict(hold=True), "hold"),
            (dict(parts=("awaiting-receipt",)), "parts"),
            (dict(latest=source.cutoff + 1), "no placement within horizon"),
            (dict(parents=(Edge("external"),)), "external or missing predecessor"),
        ]:
            base = replace(source.jobs[s.key], **change)
            c = prepare(replace(source, jobs=source.jobs | {s.key: base}), [s], events)
            p = solve(c)
            self.assertTrue(verify(c, p))
            self.assertIsNone(p.finish[AIRCRAFT])
            self.assertEqual(
                {p.blocked.get(k) for k in c.inspections.estimates}, {reason}
            )
            self.assertEqual(len(c.inspections.estimates), 30)
            if reason == "hold":
                k = next(iter(c.inspections.estimates))
                forged = replace(c, jobs=c.jobs | {k: replace(c.jobs[k], hold=False)})
                with self.assertRaisesRegex(ValueError, "inspection|allowance"):
                    verify(forged, p)

    def test_normalized_key_cannot_replace_the_display_soi_or_line(self):
        source, _ = raw_case(1)
        a, b = families()[:2]
        a = replace(a, link=Link(AIRCRAFT, "0001", "SAME-SOI"))
        b = replace(b, link=Link(AIRCRAFT, "0002", "SAME-SOI"))
        facts = [
            Fact(f"{s.key}-{n}", s.link, k, n, n)
            for s in [a, b]
            for n, k in enumerate(
                ["started", "writeup_complete", "validation_passed"], start=1
            )
        ]
        c = prepare(source, [a, b], facts)
        p = solve(c)
        f = freeze(c, p, source.cutoff + 480)
        mapped = [x for x in f.public()["assignments"] if x["soi"] == "SAME-SOI"]
        self.assertEqual({x["line_number"] for x in mapped}, {"0001", "0002"})
        self.assertEqual({x["job"] for x in mapped}, {a.key, b.key})
        self.assertEqual(restore(json.dumps(f.payload())), f)
        doc = board(c, p, Calendar.THREE_SHIFT)
        self.assertIn(b"0001", doc)
        self.assertIn(b"0002", doc)
        verify_board(c, p, doc, three_shift=True)
        with self.assertRaisesRegex(ValueError, "projection"):
            verify_board(c, p, doc.replace(b"0002", b"0001"), three_shift=True)

    def test_real_tags_keep_parent_line_even_without_a_separate_index(self):
        c, _ = raw_case(1)
        prepared = prepare(c, families(), history())
        f = freeze(prepared, solve(prepared), c.cutoff + 480)
        tags = [a for a in f.assignments if a.job.startswith("CI-")]
        self.assertEqual(len(tags), 6)
        self.assertEqual({a.line_number for a in tags}, {LINE})

    def test_no_circular_dependency_on_private_activities(self):
        c, _ = raw_case(1)
        s = families()[0]
        private = "~ci/CHECK-01/estimate/0001"
        source = replace(
            c, jobs=c.jobs | {"FINAL-RELEASE": Job(AIRCRAFT, parents=(Edge(private),))}
        )
        with self.assertRaisesRegex(ValueError, "private"):
            prepare(source, [s], [])
