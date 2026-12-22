"""The public kit is reproducible from FGI and contains no live source mapping."""

from dataclasses import is_dataclass
from importlib import import_module
import inspect
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

from migration.dictionary import catalog, SCHEMAS, ROOT
from migration.kit.match_catalog import literal, meta, suggest
from migration.kit.prove_history import prove

KIT = ROOT / "migration" / "kit"


class SourceHandoff(unittest.TestCase):
    def test_current_layouts(self):
        self.assertEqual(len(catalog), len({d["id"] for d in catalog}))
        self.assertEqual(len(catalog), len({d["contract"] for d in catalog}))
        self.assertEqual(
            set(SCHEMAS), {d["contract"] for d in catalog if d["layer"] == "SQLite"}
        )
        from service_lab.ledger import SCHEMA_TABLES

        existing = {
            "events",
            "handoffs",
            "proposals",
            "handoff_time",
            "review_sources",
            "review_facts",
            "frozen_shifts",
            "blocker_events",
        }
        private = {"publications", "reason_events", "outbox", "access_log"}
        self.assertEqual(set(SCHEMA_TABLES), private)
        self.assertEqual(set(SCHEMAS), existing | private)
        modules = set()
        typed = set()
        for record in catalog:
            self.assertRegex(record["id"], "^[a-z0-9-]+$")
            self.assertTrue(
                all(
                    isinstance(s, str) and len(s) > 10
                    for s in (record["grain"], record["join"], record["check"])
                )
            )
            for item in record["columns"]:
                self.assertGreater(len(item["intent"]), 12)
                self.assertNotIn("object at 0x", item["type"])
            if re.fullmatch(r"\w+\.py", record["source"]):
                modules.add(record["source"][:-3])
                typed.add(record["contract"])
        self.assertGreater(len(modules), 15)
        self.assertEqual(
            typed,
            {
                f"{mod}.{name}"
                for mod in modules
                for name, kind in inspect.getmembers(
                    import_module(mod), inspect.isclass
                )
                if kind.__module__ == mod and is_dataclass(kind)
            },
        )

    def test_timing_fields_exist(self):
        record = next(d for d in catalog if d["contract"] == "run_measurement")
        doc = json.loads((ROOT / "evidence" / "fleet-heldout.json").read_text())
        for row in doc["rows"]:
            self.assertFalse({c["name"] for c in record["columns"]} - row.keys())

    def test_metadata_triage_is_advisory(self):
        rows = list(meta(KIT / "sample-columns.csv"))
        hits = list(suggest(catalog, rows, ["etrac_impact", "model.Person"], 1))
        best = {h[0]: h[7] for h in hits}
        self.assertEqual(best["etrac_impact.actual_arrival"], "ACTUAL_ARRIVAL_DATE")
        self.assertEqual(best["etrac_impact.ecd"], "PROMISE_DELIVERY_DATE")
        self.assertEqual(best["model.Person.bemsid"], "EMPLOYEE_NUMBER")
        self.assertTrue(all(h[-1] == "UNREVIEWED" for h in hits))
        with self.assertRaises(ValueError):
            list(suggest(catalog, rows, ["events"]))
        self.assertEqual(
            hits,
            list(suggest(catalog, rows[::-1], ["etrac_impact", "model.Person"], 1)),
        )

    def test_metadata_format(self):
        for value in ["=formula", " \t+formula", "-5", "@link"]:
            self.assertTrue(literal(value).startswith("'"))
        with TemporaryDirectory() as d:
            source = Path(d) / "demo.csv"
            for altered in (
                "engine,schema_name,table_name,column_name,data_type,raw_value\n",
                "engine,schema_name,table_name,column_name,data_type\no,d,t,c,s\no,d,t,c,s\n",
                "engine,schema_name,table_name,column_name,data_type\no,d,t,c,\n",
            ):
                source.write_text(altered)
                with self.assertRaises(ValueError):
                    list(meta(source))

    def test_staged_history(self):
        self.assertEqual(len(list(prove())), 6)

    def test_three_dialects_are_read_only(self):
        for engine in ("oracle", "teradata", "sqlserver"):
            for purpose in ("columns", "keys", "lineage"):
                sql = (KIT / "sql" / f"{engine}-{purpose}.sql").read_text()
                sql = re.sub("--[^\n]*", "", sql).strip().lower()
                self.assertTrue(sql.startswith("select"))
                self.assertNotRegex(
                    sql,
                    r"\b(insert|delete|update|drop|grant|merge|execute|exec|alter|create|truncate)\b|;",
                )
                self.assertIn(
                    {"oracle": ":owner", "teradata": "?", "sqlserver": "@schema_name"}[
                        engine
                    ],
                    sql,
                )
                self.assertRegex(sql, r"(rownum <=|top \(?)\s*(100|200|500)")
                if purpose == "columns":
                    for name in (
                        "engine",
                        "schema_name",
                        "table_name",
                        "column_name",
                        "data_type",
                    ):
                        self.assertIn(name, sql)
        self.assertEqual(
            json.loads((KIT / "mcp.example.json").read_text())["mcpServers"][
                "approved-metadata"
            ]["disabled"],
            True,
        )


if __name__ == "__main__":
    unittest.main()
