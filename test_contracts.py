"""Integration identifiers remain bound to a single verified cutoff."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from demo_shifts import SHIFTS
from workspace import App, query_fields, schema


class ContractTests(unittest.TestCase):
    def test_urls(self):
        for arg in (
            "date=",
            "period=day&period=range",
            "shift=&elapsed=0",
            "level=team&unit=A&unit=B",
            "elapsed=",
            "duty=1&duty=2",
        ):
            with self.assertRaises(ValueError):
                query_fields(arg)
        self.assertEqual(
            query_fields("shift=night&elapsed=0&unit="),
            dict(shift="night", elapsed="0", unit=""),
        )

    def test_authorities(self):
        with TemporaryDirectory() as tmp:
            app = App(Path(tmp) / "contracts.db")
            last = None
            for shift in SHIFTS:
                q = {"shift": shift}
                sources = app.read("/api/v1/sources", q)
                opening = app.read("/api/v1/baseline", q)
                self.assertEqual(sources["plan_id"], opening["id"])
                self.assertEqual(
                    sources["revisions"]["labor"], opening["labor_revision"]
                )
                self.assertEqual(
                    sources["revisions"]["materials"], opening["material_revision"]
                )
                if last:
                    self.assertEqual(app.read("/api/v1/closure", q)["plan_id"], last)
                last = opening["id"]
                for name in (
                    "jobs",
                    "dispatch",
                    "shortages",
                    "priorities",
                    "fleet",
                    "tracker",
                ):
                    view = app.read("/api/v1/" + name, q)
                    for k in ("plan_id", "revision", "credit_date", "shift_number"):
                        self.assertEqual(sources[k], view[k], (name, k))

    def test_complete_api_contract(self):
        api = schema()
        ids = set()
        for path, item in api["paths"].items():
            for method in ("get", "post"):
                if method not in item:
                    continue
                op = item[method]
                ids.add(op["operationId"])
                content = op["responses"]["200"]["content"]
                if path.endswith(
                    ("reference/board", "economics/board", "outlook/board")
                ):
                    self.assertIn("text/html", content)
                else:
                    self.assertIn("schema", content["application/json"])
        self.assertIn("post_blocker_review", ids)
        self.assertIn("get_blocker_review", ids)
        self.assertEqual(len(ids), 58)
        self.assertEqual(
            {k for k in ids if k.startswith("get_outlook")},
            {
                "get_outlook",
                "get_outlook_parts",
                "get_outlook_decisions",
                "get_outlook_study",
                "get_outlook_forecast",
                "get_outlook_job",
                "get_outlook_board",
                "get_outlook_runtime",
                "get_outlook_tracker",
                "get_outlook_training",
                "get_outlook_inspections",
                "get_outlook_visits",
                "get_outlook_performance",
                "get_outlook_dispatch",
            },
        )
        self.assertEqual(
            next(
                p["schema"]["default"]
                for p in api["paths"]["/api/v1/outlook"]["get"]["parameters"]
                if p["name"] == "scene"
            ),
            "busy",
        )
        self.assertEqual(
            {k for k in ids if k.startswith("get_economics")},
            {
                "get_economics",
                "get_economics_study",
                "get_economics_dispatch",
                "get_economics_board",
                "get_economics_runtime",
                "get_economics_forecast",
                "get_economics_job",
                "get_economics_tracker",
                "get_economics_training",
                "get_economics_inspections",
                "get_economics_visits",
                "get_economics_performance",
            },
        )
        self.assertLessEqual({"get_inspections", "get_inspections_customer"}, ids)

        def visit(value):
            if isinstance(value, dict):
                if "$ref" in value:
                    name = value["$ref"].removeprefix("#/components/schemas/")
                    self.assertIn(name, api["components"]["schemas"])
                for v in value.values():
                    visit(v)
            if isinstance(value, list):
                for v in value:
                    visit(v)

        visit(api)
