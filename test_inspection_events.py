from dataclasses import replace
import unittest

from inspection_events import Fact, Inspection, Link, replay
from model import Job


def family(aircraft="A", line="01", soi="CHECK-1", expected=30):
    return Inspection(
        Link(aircraft, line, soi),
        f"{line}/{soi}",
        expected,
        Job(aircraft, 45, ("qa",)),
        Job(aircraft, 60, rework=True),
        Job(aircraft, 30, ("qa",)),
    )


def event(spec, at, kind, tag=None, *, work=None, **overrides):
    if kind in ("issued", "revised") and work is None:
        work = spec.estimate
    record = Fact(f"{spec.key}-{at}", spec.link, kind, at, at, tag=tag, work=work)
    return replace(record, **overrides)


class Events(unittest.TestCase):
    def setUp(self):
        self.spec = family()
        self.rows = [event(self.spec, 1, "started")]

    def add(self, *args, **kwargs):
        self.rows.append(event(self.spec, *args, **kwargs))

    def state(self, when=100):
        return replay([self.spec], reversed(self.rows), when)[self.spec.key]

    def test_completed_and_cancelled_never_create_fresh_estimates(self):
        self.assertEqual(self.state(0).remaining, 30)
        for k in range(12):
            self.add(2 + k, "issued", str(k))
        for k in range(5):
            self.add(15 + k, "resolved", str(k))
        self.assertEqual(
            (len(self.state().outstanding), self.state().remaining), (7, 18)
        )
        self.add(20, "cancelled", "5")
        self.add(21, "revised", "6", work=Job("A", 90, ("work", "work"), rework=True))
        self.assertEqual(self.state().actual_minutes, 480)
        self.assertEqual(self.state().estimated_minutes, 1080)
        self.add(22, "writeup_complete")
        self.assertEqual(self.state().remaining, 0)
        self.assertFalse(self.state().can_validate)
        self.add(23, "reopened", "0")
        self.assertEqual(
            (len(self.state().tags), len(self.state().outstanding)), (12, 7)
        )

    def test_only_explicit_writeup_then_revalidation_allows_close(self):
        self.assertFalse(self.state().can_validate)
        self.add(2, "issued", "ci")
        self.add(3, "resolved", "ci")
        self.assertEqual(self.state().remaining, 29)
        self.add(4, "validation_passed")
        with self.assertRaisesRegex(ValueError, "write-up"):
            self.state()
        self.rows.pop()
        self.add(4, "writeup_complete")
        self.assertTrue(self.state().can_validate)
        self.add(5, "validation_failed")
        self.assertEqual((self.state().remaining, self.state().failed), (0, 1))
        self.assertFalse(self.state().can_validate)
        self.add(6, "issued", "later")
        self.add(7, "writeup_complete")
        self.add(8, "resolved", "later")
        self.add(9, "validation_passed")
        self.assertEqual(self.state().phase, "Ready to close")
        self.add(10, "reopened", "ci")
        self.add(11, "baseline_completed")
        with self.assertRaisesRegex(ValueError, "successful revalidation"):
            self.state()
        self.rows.pop()
        self.add(11, "resolved", "ci")
        self.add(12, "validation_passed")
        self.add(13, "baseline_completed")
        self.assertEqual(self.state().phase, "Closed")
        self.add(14, "issued", "late")
        with self.assertRaisesRegex(ValueError, "after baseline"):
            self.state()

    def test_zero_findings_and_overrun(self):
        self.add(2, "writeup_complete")
        self.assertTrue(self.state().can_validate)
        self.rows.pop()
        for n in range(34):
            self.add(2 + n, "issued", f"T{n}")
        self.assertEqual((self.state().remaining, len(self.state().tags)), (0, 34))
        self.assertEqual(self.state().phase, "Write-up open")
        self.add(36, "writeup_complete")
        self.add(37, "validation_passed")
        with self.assertRaisesRegex(ValueError, "addressed"):
            self.state()

    def test_late_revision_duplicates_and_effective_boundary(self):
        self.add(2, "issued", "ci", recorded=12)
        self.rows.append(self.rows[-1])
        self.add(3, "writeup_complete", recorded=14)
        self.assertEqual(len(self.state(11).tags), 0)
        self.assertEqual(self.state(12).remaining, 29)
        self.assertEqual(self.state(14).remaining, 0)
        self.rows.append(replace(self.rows[-1], kind="retracted", recorded=18))
        self.assertEqual(self.state(17).remaining, 0)
        self.assertEqual(self.state(18).remaining, 29)
        self.add(30, "writeup_complete", recorded=24)
        self.assertEqual(self.state(29).remaining, 29)
        self.assertEqual(self.state(30).remaining, 0)
        self.add(31, "writeup_reopened")
        self.assertEqual(self.state().remaining, 29)

    def test_exact_owner_and_fail_closed(self):
        b = family("B", "02")
        self.add(2, "issued", "T")
        rows = self.rows + [event(b, 1, "started")]
        result = replay([self.spec, b], rows, 3)
        self.assertEqual([s.remaining for s in result.values()], [29, 30])
        for invalid in [
            event(b, 2, "issued", "T"),
            replace(rows[1], link=Link("A", "02", "CHECK-1")),
            replace(rows[1], work=Job("A", 30, rework=True)),
            event(self.spec, 2, "issued", "U", event_id="u"),
            event(self.spec, 3, "issued", "U", work=Job("B", 30, rework=True)),
            event(self.spec, 3, "issued", "U", work=Job("A", 0, rework=True)),
            event(self.spec, 3, "reopened", "T"),
            event(self.spec, 3, "resolved", "unknown"),
        ]:
            with self.assertRaises(ValueError):
                replay([self.spec, b], rows + [invalid], 100)
        with self.assertRaises(ValueError):
            replay([self.spec], rows[1:2], 3)
        with self.assertRaises(ValueError):
            replay([self.spec, self.spec], [], 1)
