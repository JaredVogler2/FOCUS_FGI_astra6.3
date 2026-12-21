"""Exercise the forward study's saved-record boundary before a full run."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from forward_audit import audit
from forward_study import measured


class ForwardDriver(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.path = self.root / "report.json"
        evidence = (
            Path(__file__).with_name("evidence") / "forward-rejected-development.json"
        )
        self.path.write_bytes(evidence.read_bytes())
        self.memory = json.loads(evidence.read_bytes())
        for row in self.memory["rows"]:
            b = row["bound"]
            b["aircraft"] = tuple(b["aircraft"])
        runner = patch("forward_study.run", return_value=self.memory)
        runner.start()
        self.addCleanup(runner.stop)

    def test_tuple_is_a_wire_array_and_strict_audit_unchanged(self):
        with self.assertRaisesRegex(ValueError, "invalid bound"):
            audit(self.memory)
        self.assertEqual(
            measured(self.root, "development"), json.loads(self.path.read_bytes())
        )

    def test_change_to_any_saved_measurement_stops_study(self):
        self.memory["rows"][0]["board_s"] -= 1
        with self.assertRaisesRegex(ValueError, "differs from measurement"):
            measured(self.root, "development")

    def test_changed_aircraft_or_invalid_bound_still_rejected(self):
        bound = self.memory["rows"][0]["bound"]
        bound["aircraft"] = bound["aircraft"][1:]
        self.path.write_text(json.dumps(self.memory))
        with self.assertRaisesRegex(ValueError, "invalid bound"):
            measured(self.root, "development")

    def test_wrong_matrix_or_source_stops_before_selection(self):
        for suite, method in (("development", "restart"), ("stress", None)):
            with self.assertRaisesRegex(ValueError, "suite or matrix mismatch"):
                measured(self.root, suite, refresh_method=method)
