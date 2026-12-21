"""Review-mode HTTP, stateless journal, as-of revisions and request isolation."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from http.client import HTTPConnection
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from api.index import handler
from hosted import route, trial
from workspace import App, Conflict


class Loopback:
    """Use the HTTP client and request handler with the same in-memory transport."""

    def __init__(self):
        self.buffer = BytesIO()
        self.served = False

    def sendall(self, data):
        self.buffer.write(data)

    def makefile(self, mode, buffering=-1):
        if not self.served:
            self.served = True
            handler(self, ("127.0.0.1", 0), None)
        data = self.buffer.getvalue()
        self.buffer = BytesIO()
        return BytesIO(data)

    def close(self):
        pass


class HostedApp(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = TemporaryDirectory()
        cls.addClassCleanup(cls.folder.cleanup)
        cls.app = App(Path(cls.folder.name) / "test.db")
        cls.rev = cls.app.data["revision"]
        cls.note = dict(
            revision=cls.rev,
            job="WO-4111",
            kind="Precedence",
            related="WO-4100",
            actor="Tester",
            note="Check dependency",
        )
        cls.shift = dict(
            job="WO-4103",
            actor=cls.app.net.jobs["WO-4103"]["crew"][0],
            version=0,
            state="Acknowledged",
            revision=cls.rev,
        )

    def simulate(self, path, journal=None, shift="day", **kwargs):
        return trial(
            self.app,
            dict(
                path=path,
                journal=[] if journal is None else journal,
                shift=shift,
                **kwargs,
            ),
        )

    def test_tab_isolation_concurrent_requests_and_cold_replay(self):
        def first(i):
            return self.simulate(
                "reviews", body=dict(self.note, note="Example " + str(i))
            )

        with ThreadPoolExecutor(max_workers=3) as pool:
            a, b, c = pool.map(first, range(3))
        self.assertEqual(a["value"]["ticket"], 1)
        self.assertEqual(a["value"], b["value"])
        self.assertEqual(b["value"], c["value"])
        self.assertFalse(self.app.log.tickets())
        journal = [a["event"]]
        second_session = self.simulate("reviews", [b["event"]])
        result = self.simulate("reviews", journal)
        self.assertNotEqual(result, second_session)
        self.assertEqual(result["value"][0]["history"][0]["note"], "Example 0")
        self.assertEqual(self.simulate("reviews", [])["value"], [])
        with TemporaryDirectory() as tmp:
            other = App(Path(tmp) / "cold.sqlite")
            self.assertEqual(
                result, trial(other, dict(journal=journal, path="reviews", shift="day"))
            )
        following = self.simulate("reviews", journal, shift="second")
        self.assertTrue(following["value"][0]["carried"])
        self.assertEqual(self.app.data["revision"], self.rev)

    def test_simulated_handoff_and_feedback_use_real_validation(self):
        first = self.simulate("handoffs", body=self.shift)
        self.assertEqual(first["value"]["state"], "Acknowledged")
        journal = [first["event"]]
        self.assertEqual(len(self.simulate("handoffs", journal)["value"]), 1)
        self.assertNotEqual(
            self.simulate("handoffs", journal), self.simulate("handoffs")
        )
        self.assertFalse(self.app.log.handoffs())
        with self.assertRaises(Conflict):
            self.simulate("handoffs", journal, body=self.shift)
        with self.assertRaises(Conflict):
            self.simulate("reviews", journal, body=dict(self.note, revision="stale"))
        reply = self.simulate("reviews", journal, body=self.note)
        journal.append(reply["event"])
        before = deepcopy(journal)
        self.assertEqual(
            self.simulate("events?after=0", journal)["value"][0]["note"],
            self.note["note"],
        )
        self.assertEqual(
            self.simulate("tracker?elapsed=360", journal)["value"]["plan_id"],
            self.app.frozen.id,
        )
        self.assertEqual(journal, before)
        self.assertEqual(self.app.log.events(), [])

    def test_startup_restores_both_lists_from_one_checked_journal(self):
        self.assertEqual(self.simulate("state")["value"], dict(reviews=[], handoffs=[]))
        journal = [
            self.simulate("reviews", body=self.note)["event"],
            self.simulate("handoffs", body=self.shift)["event"],
        ]
        for cut in ("day", "second"):
            expected = {
                table: self.simulate(table, journal, cut)["value"]
                for table in ("reviews", "handoffs")
            }
            self.assertEqual(self.simulate("state", journal, cut)["value"], expected)
        stale = deepcopy(journal)
        stale[0]["body"]["revision"] = "other snapshot"
        with self.assertRaises((Conflict, ValueError)):
            self.simulate("state", stale)
        with self.assertRaises(ValueError):
            self.simulate("state?job=WO-4103", journal)
        with self.assertRaises(ValueError):
            self.simulate("state", journal, body=self.note)
        self.assertEqual(self.app.log.tickets(), [])
        self.assertEqual(self.app.log.handoffs(), [])

    def test_no_untrusted_history_can_target_the_real_application(self):
        event = self.simulate("reviews", body=self.note)["event"]
        for invalid in (
            {"path": "outlook"},
            {"path": "../openapi.json"},
            {"path": "reviews?shift=second"},
            {"path": "tracker", "body": {}},
            {"path": "reviews", "journal": [event] * 33},
            {"path": "reviews", "journal": [{**event, "created": "tomorrow"}]},
            {"path": "reviews", "journal": [{**event, "path": "ask"}]},
            {"path": "reviews", "journal": [{**event, "shift": "unknown"}]},
            {"path": "reviews", "journal": [{**event, "body": []}]},
        ):
            with self.subTest(route=invalid["path"]), self.assertRaises(ValueError):
                self.simulate(**invalid)
        self.assertEqual(self.app.log.tickets(), [])

    def test_deployment_has_literal_rewrites_for_filter_sensitive_endpoints(self):
        from workspace import PATHS

        config = json.loads(Path(__file__).with_name("vercel.json").read_bytes())
        targets = [r for r in config["rewrites"] if r["source"].startswith("/api/v1/")]
        names = {p.replace("{id}", ":job") for p in PATHS} | {
            "ask",
            "blocker-review",
            "demo-journal",
        }
        self.assertEqual(len(targets), len(names))
        self.assertEqual(
            {r["source"] for r in targets}, {"/api/v1/" + k for k in names}
        )
        for r in targets:
            cut = r["source"].replace(":job", "SYN-100")
            uri = r["destination"].replace(":job", "SYN-100")
            self.assertEqual(route(uri + "&scene=busy"), cut + "?scene=busy")

    def test_can_reconstruct_preserved_and_rewritten_urls(self):
        for entry in ("/api/index", "/api/index.py", "/api/v1/outlook/parts"):
            self.assertEqual(
                route(
                    entry
                    + "?__fgi_path=api%2Fv1%2Foutlook%2Fparts&scene=busy&impact=SIM-LONG"
                ),
                "/api/v1/outlook/parts?scene=busy&impact=SIM-LONG",
            )
        self.assertEqual(
            route("/api/v1/outlook?scene=quiet"), "/api/v1/outlook?scene=quiet"
        )
        for path in (
            "/?__fgi_path=README.md",
            "/api/index?__fgi_path=api/v1/../openapi.json",
            "/api/index?__fgi_path=ping&__fgi_path=runs",
            "/api/index?__fgi_path=api/v1/ask%3Fshift=day",
        ):
            with self.assertRaises(ValueError):
                route(path)

    def test_serving_commit_is_bounded_and_server_supplied(self):
        sha = "a3" * 20
        for flag, branch, supplied, expected in [
            ("1", "main", sha, "vercel-main/" + sha),
            ("1", "private-branch", sha, "vercel/" + sha),
            ("1", "", sha, "vercel/" + sha),
            ("1", "main", sha + "\r\nOther: field", None),
            ("1", "main", "", None),
            ("0", "main", sha, None),
        ]:
            with (
                self.subTest(flag=flag, branch=branch, supplied=supplied),
                patch.dict(
                    "os.environ",
                    VERCEL=flag,
                    VERCEL_GIT_COMMIT_REF=branch,
                    VERCEL_GIT_COMMIT_SHA=supplied,
                ),
                patch("hosted.snapshot", return_value=self.app),
            ):
                client = HTTPConnection("127.0.0.1")
                client.sock = Loopback()
                try:
                    client.request("GET", "/ping", headers={"X-FGI-Release": "spoof"})
                    res = client.getresponse()
                    res.read()
                    self.assertEqual(res.status, 200)
                    self.assertEqual(res.getheader("X-FGI-Release"), expected)
                finally:
                    client.close()

    def test_http_routes_payload_size_and_isolation(self):
        with patch("hosted.snapshot", return_value=self.app):

            def call(url, body=None, origin="same-origin", status=200):
                client = HTTPConnection("127.0.0.1")
                client.sock = Loopback()
                try:
                    client.request(
                        "POST" if body is not None else "GET",
                        url,
                        json.dumps(body) if body is not None else None,
                        {"Content-Type": "application/json", "Sec-Fetch-Site": origin},
                    )
                    res = client.getresponse()
                    data = res.read()
                    self.assertEqual(res.status, status, (url, data[:110]))
                    self.assertEqual(res.getheader("X-FGI-Workspace"), "synthetic-tab")
                    self.assertTrue(res.getheader("Content-Security-Policy"))
                    self.assertLess(len(data), 4_500_000)
                    return (
                        json.loads(data)
                        if "application/json" in res.getheader("Content-Type")
                        else data
                    )
                finally:
                    client.close()

            self.assertIn(b"/preview.js", call("/"))
            self.assertIn(b"sessionStorage", call("/preview.js"))
            self.assertEqual(
                call("/api/index?__fgi_path=api/v1/snapshot")["revision"], self.rev
            )
            self.assertIn("paths", call("/api/index?__fgi_path=openapi.json"))
            self.assertEqual(call("/api/v1/reviews"), [])
            call("/api/v1/reviews", self.note, status=409)
            url = "/api/index?__fgi_path=api/v1/demo-journal"
            msg = dict(journal=[], path="reviews", body=self.note, shift="day")
            call(url, msg, "cross-site", 403)
            event = call(url, msg)["event"]
            self.assertEqual(
                len(
                    call(url, dict(path="reviews", shift="day", journal=[event]))[
                        "value"
                    ]
                ),
                1,
            )
            self.assertEqual(call("/api/v1/reviews"), [])
            call("/api/v1/snapshot?shift=night&shift=day", status=400)
            call("/api/index?__fgi_path=api/v1/jobs&offset=1&offset=2", status=400)
            call("/api/index?__fgi_path=api/v1/../tests", status=400)
            call("/README.md", status=404)
            call("/evidence/forward-pilot.json", status=404)
            call(url, {"journal": "x" * 16400}, status=400)
