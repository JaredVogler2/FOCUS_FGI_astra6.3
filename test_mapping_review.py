"""Evidence completeness is local and never treated as source approval."""

import csv
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys
import unittest

from build_guide import BASIC, MAPPING, grid
from migration.kit import check_mapping as audit


def rows(mapping=False):
    return list(csv.DictReader(StringIO(grid(mapping).decode())))


def binding(r, n):
    data = {k: f"fixture-private-{n}" for k in audit.COLUMNS}
    data.update(
        mapping_id=f"ID{n}",
        decision="APPROVED_SOURCE",
        approval_date="2031-01-03",
        exception="",
    )
    return r | data


class EvidenceReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = rows()
        cls.fields = [r for r in cls.catalog if r["contract"] == "etrac_impact"]
        cls.policy = next(r for r in cls.catalog if r["layer"] == "Policy")

    def report(self, data):
        return audit.inspect(self.catalog, data, ["etrac_impact"])

    def test_template_and_blank(self):
        self.assertEqual(tuple(audit.BASIC), BASIC)
        self.assertEqual(tuple(audit.COLUMNS), MAPPING)
        s = audit.inspect(self.catalog, rows(True))
        self.assertEqual(
            s["checked_fields"],
            sum(r["layer"] in {"Input", "Policy"} for r in self.catalog),
        )
        self.assertEqual(s["blocked_fields"], s["checked_fields"])
        self.assertEqual(s["documented_fields"], 0)
        self.assertEqual(
            audit.inspect(self.catalog, rows(True), everything=True)["checked_fields"],
            len(self.catalog),
        )
        self.assertEqual(
            self.report([])["reason_counts"], {"missing target": len(self.fields)}
        )

    def test_references_and_incomplete_evidence(self):
        data = [binding(r, i) for i, r in enumerate(self.fields)]
        data.append(binding(self.policy, 90) | dict(decision="APPROVED_POLICY"))
        data[1].update(decision="APPROVED_CALCULATION", source_columns="ID0 | ID90")
        data[2].update(decision="APPROVED_CALCULATION", source_columns="ID1")
        self.assertEqual(self.report(data)["blocked_fields"], 0)
        data[-1]["test_reference"] = "TBD"
        report = self.report(data)
        self.assertEqual(report["reason_counts"], {"incomplete upstream evidence": 2})
        self.assertEqual(report["blocked_fields"], 2)
        self.assertNotIn("fixture-private", json.dumps(report))
        data[-1]["test_reference"] = "Synthetic proof"
        data[0].update(decision="APPROVED_CALCULATION", source_columns="ID2")
        self.assertEqual(
            self.report(data)["reason_counts"],
            {"dependency cycle or downstream of cycle": 3},
        )
        data[0].update(source_columns="NO-ID")
        self.assertEqual(
            self.report(data)["reason_counts"],
            {"incomplete upstream evidence": 2, "missing or ambiguous dependency": 1},
        )

    def test_suggested_destinations_cannot_supply_source_evidence(self):
        data = [binding(r, i) for i, r in enumerate(self.fields)]
        data[0].update(schema_name="", object_name="")
        self.assertEqual(
            self.report(data)["reason_counts"],
            {"missing schema_name": 1, "missing object_name": 1},
        )
        data[0]["suggested_table_name"] = "WEB_APP.FOCUS_FGI_SOI_REQUIREMENTS"
        with self.assertRaisesRegex(ValueError, "differs from this release"):
            self.report(data)

    def test_all_bindings_and_no_policy_bypass(self):
        data = [binding(r, i) for i, r in enumerate(self.fields)]
        extra = binding(self.fields[0], 30)
        data.append(extra)
        self.assertEqual(self.report(data)["blocked_fields"], 0)
        for name, value, issue in [
            ("mapping_id", "ID1", "duplicate mapping ID"),
            ("approval_date", "2031-02-29", "approval date needs YYYY-MM-DD"),
            ("approved_by", "unknown", "missing approved_by"),
            ("exception", "Under review", "open exception"),
            ("decision", "APPROVED_POLICY", "policy cannot supply an operational fact"),
            ("decision", "UNREVIEWED", "needs decision"),
            ("schema_name", "=private()", "review formula-like cell"),
        ]:
            with self.subTest(issue=issue):
                self.assertIn(
                    issue,
                    self.report(data[:-1] + [extra | {name: value}])["reason_counts"],
                )

    def test_cli_fails_on_drift_and_omits_values(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / "test.csv"
            catalog = Path(tmp) / "catalog.csv"
            catalog.write_bytes(grid())
            cmd = [
                sys.executable,
                "-S",
                audit.__file__,
                str(source),
                "--catalog",
                str(catalog),
                "--contract",
                "etrac_impact",
            ]
            for expected in (0, 1, 2):
                data = [binding(r, i) for i, r in enumerate(self.fields)]
                if expected == 1:
                    data[0]["decision"] = "fixture-private-candidate"
                if expected == 2:
                    data[0]["intent"] = "fixture-private-drift"
                with source.open("w", encoding="utf-8-sig", newline="") as f:
                    writer = csv.DictWriter(f, fieldnames=BASIC + MAPPING)
                    writer.writeheader()
                    writer.writerows(data)
                r = subprocess.run(cmd, capture_output=True, text=True)
                self.assertEqual(r.returncode, expected)
                self.assertNotIn("fixture-private", r.stdout + r.stderr)
                if expected != 2:
                    self.assertEqual(json.loads(r.stdout)["blocked_fields"], expected)
