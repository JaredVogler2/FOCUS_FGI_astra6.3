"""CI effort must affect releases without creating a new source of completions."""

from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from benchmark import board, lead, restore, serialize
from fgi_scope import Result
from inspection_demo import AIRCRAFT, IMPACT, families, history, raw_case, snapshot
from inspection_events import Fact
from inspections import prepare
from model import Booking, Edge, Job
from planner import solve
from shift_cycle import Archive, compare, freeze
from verify import verify, verify_board
from workload import Calendar


class InspectionPlanning(unittest.TestCase):
    def test_nine_baselines_reserve_real_qualified_capacity(self):
        c, p, f = snapshot(0)
        self.assertEqual(len(c.inspections.estimates), 270)
        self.assertEqual(len(f.appointments), 1)
        self.assertEqual(f.appointments[0].phase, "opening")
        self.assertEqual(
            len([k for k, _ in f.source.open_work if k.startswith("CHECK-")]), 9
        )
        self.assertFalse(set(dict(f.source.open_work)) & set(c.inspections.activities))
        self.assertFalse(c.inspections.deferred.intersection(b.key for b in lead(c, p)))
        self.assertNotIn("CHECK-01", [a.job for a in f.assignments])
        self.assertEqual(p.total, 45750)
        raw, _ = raw_case(0)
        zero = prepare(raw, [replace(s, expected=0) for s in families()], history())
        alternative = solve(zero)
        self.assertGreater(p.finish[AIRCRAFT], alternative.finish[AIRCRAFT])
        self.assertGreater(p.total, alternative.total)
        self.assertTrue(set(c.locks).issubset(p.work))
        self.assertTrue(verify(c, restore(serialize(p))))
        starts = {b.key: b.start for b in p.work}
        for k in c.inspections.estimates:
            self.assertGreaterEqual(starts[k], f.until)
            parent = c.inspections.activities[k].baseline
            self.assertLess(starts[k], starts[parent])
        self.assertTrue(
            all(starts[k] < starts["FINAL-RELEASE"] for k in c.inspections.balances)
        )

    def test_real_work_replaces_once_and_inherits_no_placeholder_staff(self):
        case, p, f = snapshot(1)
        counts = case.inspections.balances["CHECK-01"]
        self.assertEqual(
            (len(counts.tags), len(counts.outstanding), counts.remaining), (12, 7, 18)
        )
        self.assertEqual((counts.estimated_minutes, counts.actual_minutes), (1080, 660))
        self.assertEqual(p.blocked[IMPACT], "parts")
        self.assertIsNone(p.total)
        self.assertIsNone(p.finish[AIRCRAFT])
        issued = [a for a in f.assignments if a.job.startswith("CI-")]
        self.assertEqual(len(issued), 6)
        self.assertEqual(issued[0].job, "CI-01-006")
        self.assertEqual((len(issued[0].crew), issued[0].effort), (2, 180))
        self.assertTrue(all(a.bemsids and a.team == "Interiors" for a in issued))
        self.assertNotIn("CI-01-001", [k for k, _ in f.source.open_work])
        self.assertTrue(verify(case, p))
        source, _ = raw_case(1)
        tag = counts.outstanding[0]
        rows = tuple(
            replace(r, open_jobs=r.open_jobs + (tag.key,))
            if r.aircraft == AIRCRAFT
            else r
            for r in source.rows
        )
        common = replace(source, rows=rows, jobs=source.jobs | {tag.key: tag.work})
        self.assertEqual(prepare(common, families(), history()), case)
        dirty = replace(
            common, jobs=common.jobs | {tag.key: replace(tag.work, hold=True)}
        )
        with self.assertRaisesRegex(ValueError, "Conflicting actual CI job"):
            prepare(dirty, families(), history())
        with self.assertRaisesRegex(ValueError, "unexpanded"):
            prepare(case, families(), history())

    def test_acceptance_before_completion_and_separate_appointment_credit(self):
        cuts = [snapshot(i) for i in range(5)]
        night, p, f = cuts[2]
        first, second = [
            night.inspections.balances[k] for k in ("CHECK-01", "CHECK-02")
        ]
        self.assertEqual((first.remaining, first.phase), (0, "Ready to revalidate"))
        self.assertEqual((len(second.tags), second.remaining), (34, 0))
        self.assertEqual([a.phase for a in f.appointments], ["revalidation"])
        self.assertFalse(any(b.key == "CHECK-01" for b in lead(night, p)))
        after = cuts[3][2]
        self.assertIn("CHECK-01", [a.job for a in after.assignments])
        self.assertNotIn("CHECK-01", dict(cuts[4][2].source.open_work))
        with TemporaryDirectory() as tmp:
            log = Archive(Path(tmp) / "inspection.db")
            saved = tuple(f for c, p, f in cuts)
            self.assertEqual(log.record(saved), saved)
            self.assertEqual(Archive(log.path).record(saved), saved)
            first_close = compare(saved[0], saved[1].source)
            self.assertEqual(first_close["planned"], 1)
            self.assertEqual(len(first_close["new_open"]), 7)
            self.assertEqual(len(first_close["unplanned"]), 5)
            next_close = compare(saved[1], saved[2].source)
            self.assertEqual(next_close["earned"], 7)
            self.assertEqual(next_close["unplanned"], [IMPACT])
            self.assertFalse(
                any(
                    k.startswith("~ci")
                    for k in next_close["new_open"] + next_close["unplanned"]
                )
            )
            with self.assertRaisesRegex(ValueError, "conflict"):
                log.record([replace(saved[0], inspection_revision="new")])
        for c, p, f in cuts:
            data = board(c, p, Calendar.THREE_SHIFT)
            self.assertNotIn(b"~ci/", data)
            cells = verify_board(c, p, data, three_shift=True)
            self.assertEqual(len(cells), len(f.assignments) + len(f.appointments))
        with self.assertRaisesRegex(ValueError, "inspection revision"):
            board(night, cuts[4][1])
        with self.assertRaisesRegex(ValueError, "inspection revision"):
            verify_board(night, cuts[4][1], board(night, cuts[2][1]))
        night_plan = cuts[2][1]
        clean = board(night, night_plan)
        self.assertIn(b"Revalidate", clean)
        with self.assertRaisesRegex(ValueError, "projection"):
            verify_board(night, night_plan, clean.replace(b"Revalidate", b"Baseline"))

    def test_reaching_target_does_not_authorize_revalidation(self):
        raw, _ = raw_case(1)
        spec = replace(families()[0], expected=1)
        facts = [
            Fact("start", spec.link, "started", 1, 1),
            Fact("create", spec.link, "issued", 2, 2, tag="T", work=spec.estimate),
            Fact("end", spec.link, "resolved", 3, 3, tag="T"),
        ]
        c = prepare(raw, [spec], facts)
        p = solve(c)
        (phase,) = c.inspections.activities
        self.assertIn(phase, c.inspections.deferred)
        self.assertNotIn(phase, [b.key for b in lead(c, p)])
        changed = deepcopy(p)
        i = next(i for i, b in enumerate(p.work) if b.key == phase)
        changed.work[i] = replace(p.work[i], start=c.slots[0].start)
        with self.assertRaisesRegex(ValueError, "conditional work on lead"):
            verify(c, changed)
        forged = replace(c, inspections=replace(c.inspections, deferred=frozenset()))
        with self.assertRaisesRegex(ValueError, "inspection admission"):
            verify(forged, p)
        tampered = replace(c, jobs=c.jobs | {spec.key: raw.jobs[spec.key]})
        with self.assertRaisesRegex(ValueError, "baseline gate"):
            verify(tampered, p)

    def test_holds_unknown_inputs_and_impossible_locks(self):
        c, _ = raw_case(0)
        k = "CHECK-01"
        locked = replace(
            c, locks=c.locks + (Booking(k, c.slots[0].start, ("Riley Lane",)),)
        )
        with self.assertRaisesRegex(ValueError, "protected"):
            prepare(locked, families(), [])
        held = replace(c, jobs=c.jobs | {k: replace(c.jobs[k], hold=True)})
        result = prepare(held, families(), [])
        p = solve(result)
        self.assertIsNone(p.total)
        self.assertEqual(p.blocked[k], "hold")
        self.assertFalse(freeze(result, p, c.cutoff + 480).appointments)
        missing = replace(
            families()[0], estimate=replace(families()[0].estimate, requirements=None)
        )
        proposal = prepare(c, [missing], [])
        p = solve(proposal)
        self.assertIsNone(p.total)
        self.assertTrue(
            all(
                p.blocked[x] == "unknown certification requirements"
                for x in proposal.inspections.estimates
            )
        )
        dirty = replace(
            c, jobs=c.jobs | {"FINAL-RELEASE": Job(AIRCRAFT, parents=(Edge(k, "SS"),))}
        )
        with self.assertRaisesRegex(ValueError, "finish precedence"):
            prepare(dirty, families(), [])

    def test_no_pre_gate_dispatch_or_resurrection(self):
        source, _ = raw_case(1)
        state = next(r for r in source.rows if r.aircraft == AIRCRAFT)
        unknown = Result(AIRCRAFT, None, state.open_jobs, (), "unknown_date")
        hidden = prepare(
            replace(
                source, rows=tuple(unknown if r == state else r for r in source.rows)
            ),
            families(),
            history(),
        )
        p = solve(hidden)
        self.assertNotIn(AIRCRAFT, p.finish)
        self.assertFalse(any(hidden.jobs[b.key].aircraft == AIRCRAFT for b in p.work))
        self.assertIn("CI-01-001", hidden.completed)
        self.assertEqual(hidden.inspections.balances["CHECK-01"].remaining, 18)
        source, _ = raw_case(1)
        c = prepare(source, families(), history())
        self.assertNotIn("CI-01-001", [b.key for b in solve(c).work])
