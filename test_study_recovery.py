"""Interruptions never waive physical checks or pool partial timing experiments."""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from audit_fleet import TIMES, search_path
from experiments.continue_forward import prefix
from experiments.recheck_study import fingerprint, recheck
from workload import encode


class RecoveryTests(TestCase):
    def setUp(self):
        base = TemporaryDirectory()
        self.addCleanup(base.cleanup)
        self.root = Path(base.name)
        self.folder = self.root / "development"
        self.folder.mkdir()
        fixture = (
            Path(__file__).with_name("evidence") / "forward-rejected-development.json"
        )
        self.doc = json.loads(fixture.read_bytes())
        self.revision = self.doc["git"]
        self.store()

    def store(self):
        (self.folder / "report.json").write_bytes(encode(self.doc))
        (self.folder / "completed.json").write_bytes(encode(self.doc))
        (self.folder / "settings.json").write_bytes(
            encode({k: v for k, v in self.doc.items() if k != "rows"})
        )

    def test_prefix_requires_same_revision_and_complete_matrix(self):
        self.assertEqual(prefix(self.root, self.revision), [self.doc])
        with self.assertRaisesRegex(ValueError, "mismatched measurement"):
            prefix(self.root, "0" * 40)
        self.doc["rows"].pop()
        self.store()
        with self.assertRaisesRegex(ValueError, "missing comparisons"):
            prefix(self.root, self.revision)

    def test_cannot_skip_earlier_family_or_continue_partial_later_one(self):
        other = self.root / "stress"
        other.mkdir()
        with self.assertRaisesRegex(ValueError, "leading suites"):
            prefix(self.root, self.revision)
        other.rename(self.root / "heldout")
        with self.assertRaisesRegex(ValueError, "interrupted suite"):
            prefix(self.root, self.revision)

    def test_settings_and_completion_record_must_match(self):
        for name in ("settings.json", "completed.json"):
            with self.subTest(file=name):
                self.store()
                (self.folder / name).write_bytes(b"{}")
                with self.assertRaisesRegex(ValueError, "Changed completed"):
                    prefix(self.root, self.revision)

    def test_previous_failure_marker_is_not_a_receipt(self):
        (self.folder / "failure.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "interrupted suite"):
            prefix(self.root, self.revision)
        with self.assertRaisesRegex(ValueError, "Different measurement"):
            recheck((self.folder, True, self.revision, fingerprint(self.folder)))

    def test_forward_full_audit_requires_witnesses_and_unchanged_files(self):
        old = fingerprint(self.folder)
        with patch("forward_audit.audit") as audit, redirect_stdout(StringIO()):
            self.assertEqual(
                recheck((self.folder, True, self.revision, old)),
                ("development", self.doc),
            )
            audit.assert_called_once_with(self.doc, self.folder, witnesses=True)
            extra = self.folder / "dispatch.json"
            extra.write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "Files changed"):
                recheck((self.folder, True, self.revision, old))
            new = fingerprint(self.folder)
            extra.rename(self.folder / "forecast.json")
            self.assertNotEqual(fingerprint(self.folder), new)

    def test_control_full_audit_checks_unchanged_measurement(self):
        with (
            patch("fleet_study.inputs", return_value={}) as read,
            redirect_stdout(StringIO()),
        ):
            with self.assertRaisesRegex(ValueError, "Study changed during audit"):
                recheck((self.folder, False, self.revision, fingerprint(self.folder)))
            read.assert_called_once_with(self.folder, "development", verify_files=True)


class RepeatedMeasurements(TestCase):
    """The 22 excluded rows must agree with their independent repeat on all outcomes."""

    def compare_repeat(self, fresh):
        suite = fresh["suite"]
        home = Path(__file__).with_name("evidence")
        if suite == "development":
            original = json.loads(
                (home / "forward-rejected-development.json").read_bytes()
            )
            before = original.pop("rows")
            self.assertEqual(len(before), 12)
            self.assertNotEqual(original.pop("git"), fresh["git"])
        else:
            self.assertEqual(suite, "challenge_b")
            excluded = json.loads((home / "forward-interrupted.json").read_bytes())
            self.assertIs(excluded["excluded"], True)
            original = excluded["settings"]
            before = excluded["cycles"]
            self.assertEqual(len(before), 10)
            self.assertEqual(original.pop("git"), fresh["git"])
        self.assertEqual(
            original, {k: v for k, v in fresh.items() if k not in ("git", "rows")}
        )
        index = {(r["scene"], r["method"]): r for r in fresh["rows"]}
        self.assertEqual(len(fresh["rows"]), 12)
        self.assertEqual(len(index), 12)
        self.assertEqual(len({(r["scene"], r["method"]) for r in before}), len(before))
        for row in before:
            with self.subTest(suite=suite, scene=row["scene"], method=row["method"]):
                repeated = index[row["scene"], row["method"]]
                self.assertEqual(search_path(row), search_path(repeated))
                # Interrupted paths have no cross-method pairing until a whole
                # scene has been timed. Individual outcomes must all be equal.
                self.assertEqual(row.keys() | {"paired"}, repeated.keys())
                for key in row.keys() - set(TIMES) - {"trials"}:
                    self.assertEqual(row[key], repeated[key], key)

    def test_repeat_matches_all_excluded_scheduling_and_pricing_decisions(self):
        home = Path(__file__).with_name("evidence") / "forward"
        for key in ("development", "challenge_b"):
            self.compare_repeat(json.loads((home / f"{key}.json").read_bytes()))
