"""Test every downloadable handoff as a portable, static website."""

import csv
from html.parser import HTMLParser
from io import BytesIO, StringIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from urllib.parse import urlsplit
from zipfile import ZipFile

import build_guide as build
from migration.dictionary import catalog
from service_lab.contract import schema as service_schema
from migration.site import PAGES
from workspace import DOCS, WEB, schema


class Page(HTMLParser):
    def __init__(self, body):
        super().__init__()
        self.ids = []
        self.targets = []
        self.labels = []
        self.feed(body.decode())

    def handle_starttag(self, tag, attrs):
        names = dict(attrs)
        if "id" in names:
            self.ids.append(names["id"])
        if "href" in names or "src" in names:
            self.targets.append((tag, names.get("href", names.get("src"))))
        if tag == "button":
            self.labels.append(names.get("type"))


class Guide(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = build.render()

    def test_reproducible(self):
        self.assertEqual(set(self.files), {d[1:] for d in DOCS})
        for name, data in self.files.items():
            self.assertEqual((WEB / name).read_bytes(), data, name)
        with TemporaryDirectory() as d:
            p = Path(d)
            (p / "guide").mkdir()
            (p / "guide" / "unexpected").write_text("reject")
            with self.assertRaisesRegex(ValueError, "Unexpected files"):
                build.build(target=p)

    def inspect_site(self, contents):
        pages = {
            name: Page(data)
            for name, data in contents.items()
            if name.endswith(".html")
        }
        self.assertIn("index.html", pages)
        for name, page in pages.items():
            self.assertEqual(len(page.ids), len(set(page.ids)), name)
            self.assertNotIn("{{", contents[name].decode())
            self.assertNotIn("Download Back to top", contents[name].decode())
            self.assertNotIn("/workspace/", contents[name].decode())
            self.assertTrue(all(t == "button" for t in page.labels))
            for tag, link in page.targets:
                parsed = urlsplit(link)
                if parsed.scheme:
                    self.assertEqual(tag, "a", link)
                    self.assertEqual(parsed.scheme, "https")
                    self.assertIn(parsed.hostname, {"docs.posit.co", "kiro.dev"})
                    continue
                self.assertFalse(parsed.netloc)
                self.assertFalse(link.startswith("/"), (name, link))
                target = parsed.path or name
                self.assertIn(target, contents, (name, link))
                if parsed.fragment:
                    self.assertIn(parsed.fragment, pages[target].ids, (name, link))
        return pages

    def test_local_link_and_fragment_integrity(self):
        for folder in ("guide/", "api-docs/"):
            pages = self.inspect_site(
                {
                    name[len(folder) :]: value
                    for name, value in self.files.items()
                    if name.startswith(folder)
                }
            )
            if folder == "guide/":
                self.assertEqual(len(PAGES), len(pages))
                self.assertTrue(
                    {record["id"] for record in catalog}
                    <= set(pages["catalog.html"].ids)
                )
                self.assertEqual(
                    33,
                    len(
                        [
                            k
                            for k in pages["integration.html"].ids
                            if k.startswith("rule-")
                        ]
                    ),
                )
                self.assertIn("get-outlook-runtime", pages["api.html"].ids)

    def test_archives_are_self_contained(self):
        for name in (
            "guide/kiro-kit.zip",
            "guide/guide-site.zip",
            "api-docs/api-docs.zip",
        ):
            with ZipFile(BytesIO(self.files[name])) as z:
                self.assertIsNone(z.testzip())
                self.assertEqual(len(z.namelist()), len(set(z.namelist())))
                self.assertTrue(
                    all(
                        not Path(n).is_absolute() and ".." not in Path(n).parts
                        for n in z.namelist()
                    )
                )
                self.inspect_site({n: z.read(n) for n in z.namelist()})
                self.assertEqual(json.loads(z.read("openapi.json")), schema())
                self.assertEqual(
                    json.loads(z.read("service-openapi.json")), service_schema()
                )
                if name.endswith("api-docs.zip"):
                    self.assertEqual(
                        set(z.namelist()),
                        {
                            "openapi.json",
                            "service-openapi.json",
                            "guide.css",
                            "guide.js",
                            "index.html",
                        },
                    )
                elif name.endswith("guide-site.zip"):
                    self.assertEqual(
                        z.read("kiro-kit.zip"), self.files["guide/kiro-kit.zip"]
                    )
                else:
                    self.assertEqual(
                        len([n for n in z.namelist() if n.endswith(".sql")]), 12
                    )
                    self.assertEqual(
                        {n for n in z.namelist() if n.endswith(".py")},
                        {
                            "prove_history.py",
                            "match_catalog.py",
                            "check_mapping.py",
                            "ask_focus_eval.py",
                        },
                    )
                    self.assertEqual(
                        z.read("LLM_HANDOFF.md"),
                        (build.ROOT / "LLM_HANDOFF.md").read_bytes(),
                    )
                    for entry in (
                        "ask_focus_eval.py",
                        "ask_focus_eval.json",
                        "ask_focus_intent.schema.json",
                    ):
                        self.assertEqual(
                            z.read(entry), (build.KIT / entry).read_bytes()
                        )

    def test_posit_handoff_follows_both_contracts(self):
        # The private status read does not exist in the combined demo.
        with ZipFile(BytesIO(self.files["guide/kiro-kit.zip"])) as kit:
            brief = "POSIT_API_HANDOFF.md"
            self.assertEqual(kit.read(brief), (build.ROOT / brief).read_bytes())
            for name in ("README.md", "prompts.md", "handoff.html", "connect.html"):
                self.assertIn(brief, kit.read(name).decode(), name)
            self.assertIn("connect.html#split", kit.read("handoff.html").decode())
            service = json.loads(kit.read("service-openapi.json"))["paths"]
            demo = json.loads(kit.read("openapi.json"))["paths"]
            self.assertIn("get", service["/api/v1/status"])
            self.assertIn("get", service["/api/v1/outlook/dispatch"])
            self.assertIn("get", demo["/api/v1/outlook/dispatch"])
            self.assertNotIn("/api/v1/status", demo)
            for name in ("board", "parts", "tracker", "runtime"):
                path = "/api/v1/outlook/" + name
                self.assertIn("get", demo[path])
                self.assertNotIn(path, service)
            self.assertIn(brief, self.files["api-docs/index.html"].decode())

    def test_rehearse_kit(self):
        with TemporaryDirectory() as d:
            with ZipFile(BytesIO(self.files["guide/kiro-kit.zip"])) as z:
                z.extractall(d)

            def run(args):
                return subprocess.check_output(
                    [sys.executable, "-S", *args], cwd=d, text=True
                )

            self.assertEqual(run(["prove_history.py"]).count("PASS"), 6)
            prompts = run(["-I", "-B", "ask_focus_eval.py", "--export"]).splitlines()
            self.assertEqual(len(prompts), 20)
            for row in prompts:
                self.assertEqual(set(json.loads(row)), {"case_id", "messages"})
            ranked = list(
                csv.DictReader(
                    StringIO(
                        run(
                            [
                                "match_catalog.py",
                                "sample-columns.csv",
                                "--contract",
                                "etrac_impact",
                            ]
                        )
                    )
                )
            )
            self.assertTrue(
                any(
                    r["target"] == "etrac_impact.ecd"
                    and r["order"] == "1"
                    and r["column_name"] == "PROMISE_DELIVERY_DATE"
                    for r in ranked
                )
            )
            self.assertTrue(all(r["decision"] == "UNREVIEWED" for r in ranked))
            check = subprocess.run(
                [
                    sys.executable,
                    "-S",
                    "check_mapping.py",
                    "mapping.csv",
                    "--contract",
                    "etrac_impact",
                ],
                text=True,
                cwd=d,
                capture_output=True,
            )
            self.assertEqual(check.returncode, 1)
            packet = json.loads(check.stdout)
            self.assertEqual(packet["checked_fields"], 11)
            self.assertEqual(packet["documented_fields"], 0)
            self.assertEqual(packet["reason_counts"], {"needs decision": 11})

    def test_empty_approval_workbook(self):
        mapping = list(
            csv.DictReader(StringIO(self.files["guide/mapping.csv"].decode()))
        )
        self.assertTrue(all(all(not r[key] for key in build.MAPPING) for r in mapping))
        expected = [
            (d["contract"], c["name"], c["intent"])
            for d in catalog
            for c in d["columns"]
        ]
        for name in ("mapping", "catalog"):
            data = csv.DictReader(StringIO(self.files[f"guide/{name}.csv"].decode()))
            self.assertEqual(
                [(r["contract"], r["field"], r["intent"]) for r in data], expected
            )
        self.assertEqual(
            json.loads(self.files["guide/catalog.json"])["records"], catalog
        )

    def test_suggested_tables_follow_record_grain_across_downloads(self):
        worksheet = self.files["guide/mapping.csv"]
        names = {}
        for filename in ("mapping", "catalog"):
            reader = csv.DictReader(
                StringIO(self.files[f"guide/{filename}.csv"].decode())
            )
            self.assertEqual(
                reader.fieldnames[:3], ["contract", "field", "suggested_table_name"]
            )
            for row in reader:
                name = row["suggested_table_name"]
                self.assertRegex(
                    name, r"^WEB_APP\.FOCUS_FGI_[A-Z][A-Z0-9]*(_[A-Z0-9]+)*$"
                )
                self.assertLessEqual(len(name.split(".")[1]), 30)
                self.assertEqual(names.setdefault(row["contract"], name), name)
        self.assertEqual(len(set(names.values())), len(catalog))
        self.assertEqual(names["etrac_impact"], "WEB_APP.FOCUS_FGI_ETRAC_PART_IMPACTS")
        self.assertEqual(names["model.Job"], "WEB_APP.FOCUS_FGI_SOI_REQUIREMENTS")
        self.assertEqual(
            names["mechanic_touches"], "WEB_APP.FOCUS_FGI_MECHANIC_SOI_TOUCHES"
        )
        for record in catalog:
            self.assertEqual(record["suggested_table_name"], names[record["contract"]])
            self.assertIn(
                record["suggested_table_name"].encode(),
                self.files["guide/catalog.html"],
            )
        for filename in ("kiro-kit", "guide-site"):
            with ZipFile(BytesIO(self.files[f"guide/{filename}.zip"])) as archive:
                self.assertEqual(archive.read("mapping.csv"), worksheet)

    def test_date_boundary_example(self):
        page = self.files["guide/index.html"].decode()
        self.assertIn("2031-01-06 · S3", page)
        self.assertEqual(page.count("<dd>Pre-gate</dd>"), 1)
        self.assertEqual(page.count("<dd>In scope</dd>"), 3)
        self.assertIn("Jan 27 · 06:00 (cap)", page)
        self.assertIn("Jan 09 · 00:00", page)


if __name__ == "__main__":
    unittest.main()
