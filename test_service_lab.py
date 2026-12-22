"""End-to-end, policy, concurrency and failure tests for the opt-in rehearsal."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from io import BytesIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import urljoin, urlsplit

from etrac import stamp
from forward_release import replay
from service_lab import worker
from service_lab.access import Grant
from service_lab.http import Application
from service_lab.ledger import Ledger, Error
from service_lab.manifest import manifest, checkpoints
from service_lab.service import Service
from service_lab import service


GRANTS = {
    "worker": Grant("mechanic", "work", "SIM-P461"),
    "worker2": Grant("mechanic", "work", "SIM-P401"),
    "supervisor": Grant("lead", "work"),
    "qa": Grant("lead", "qa"),
    "quality": Grant("desk", desk="Quality"),
    "me": Grant("desk", desk="Manufacturing engineering"),
    "ie": Grant("desk", desk="Industrial engineering"),
    "supply": Grant("desk", desk="Fulfillment"),
    "review": Grant("reviewer"),
    "manager": Grant("manager"),
    "agent": Grant("consumer"),
}
REPORT = dict(
    action="report",
    job="A14-0001",
    note="Simulated order was missing",
    cause="material",
    observed_minute=340,
)


class Rehearsal(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = replay()
        cls.proofs = {}
        for scene in ("busy", "late"):
            marks = checkpoints(cls.model, scene)
            # Full source reconstruction once per test run. Reuse only the
            # verified fixture for repeated transaction/failure simulations.
            doc = worker.fixture(cls.model, scene, marks)
            assert doc == manifest(cls.model, scene, marks)
            cls.proofs[scene] = doc

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = Ledger(Path(directory.name) / "service.db")
        self.store.initialize()
        self.at = self.proofs["busy"]["cut"] + 360

        def fixture(model, scene, marks):
            expected = manifest(model, scene, marks)
            self.assertEqual(expected, self.proofs[scene])
            return self.proofs[scene]

        self.enterContext(patch.object(worker, "fixture", fixture))
        self.publish("busy", 0)
        self.server = Service(self.store, self.model, GRANTS, self.clock)
        self.app = Application(self.server)

    def clock(self):
        return self.at

    def publish(self, scene, expected):
        return worker.promote(
            self.store,
            self.model,
            scene,
            checkpoints(self.model, scene),
            expected,
            self.clock,
        )

    def close(self, expected=1):
        self.at = self.proofs["late"]["cut"]
        self.publish("late", expected)

    def read(self, user, op, **params):
        return self.server.request(user, op, params)["data"]

    def command(self, version, event=REPORT, **args):
        with self.store.session() as db:
            row = self.store.current(db)
        result = dict(
            epoch=row["epoch"],
            plan_id=row["plan"],
            key=f"evidence-{version}",
            version=version,
            event=event,
        )
        return result | args

    def post(self, user, cmd):
        return self.server.request(user, "submit", cmd, write_authorized=True)["data"]

    @contextmanager
    def rejected(self, status, code=None):
        with self.assertRaises(Error) as detail:
            yield
        self.assertEqual(detail.exception.status, status, str(detail.exception))
        if code:
            self.assertEqual(detail.exception.code, code)

    def test_opening_only_person_and_team_assignments(self):
        permitted = self.read("worker2", "dispatch")
        self.assertEqual(
            [r["job"] for r in permitted["assignments"]],
            ["A00-0180", "A14-1740", "A14-0300"],
        )
        self.assertTrue(permitted["assignments"][0]["protected"])
        full = self.read("manager", "dispatch")
        self.assertEqual(len(full["assignments"]), 390)
        self.assertFalse(
            {r["job"] for r in full["assignments"]} & set(self.model.pending["busy"])
        )
        teams = [
            self.read(name, "dispatch")["assignments"] for name in ["supervisor", "qa"]
        ]
        self.assertEqual(
            [set(r["team"] for r in table) for table in teams], [{"work"}, {"qa"}]
        )
        self.assertEqual(sum(map(len, teams)), 390)
        self.assertEqual(
            self.read("worker2", "dispatch", aircraft="A00")["assignments"],
            permitted["assignments"][:1],
        )
        self.assertEqual(
            self.read("worker2", "dispatch", aircraft="A09")["assignments"], []
        )
        for params in [
            {"team": "qa"},
            {"bemsid": "SIM-P461"},
            {"role": "manager"},
            {"scene": "quiet"},
        ]:
            with self.rejected(400):
                self.read("worker2", "dispatch", **params)

    def test_locked_role_scopes_and_machine_redaction(self):
        for bad in [
            ("mechanic", "qa", ""),
            ("mechanic", "work", "*"),
            ("lead", "all"),
            ("desk",),
            ("customer",),
        ]:
            with self.rejected(403):
                Grant(*bad)
        for who, status in [(None, 401), ("supervisor ", 403), ("view-only", 403)]:
            with self.rejected(status):
                self.read(who, "status")
        for who in ("worker", "qa", "quality", "review"):
            for channel in ("mcp", "acp"):
                with self.rejected(403):
                    self.server.request(who, "dispatch", channel=channel)
        signals = self.read("worker", "decisions")
        self.assertEqual(signals["team"], "work")
        self.assertNotIn("fleet", signals)
        self.assertTrue(
            all(
                r["team"] == "work" and "delta" not in r
                for r in signals["page"]["items"]
            )
        )
        for params in [
            {"level": "team", "unit": "qa"},
            {"aircraft": "A14"},
            {"panel": "risk"},
        ]:
            with self.rejected(403):
                self.read("supervisor", "decisions", **params)
        for user, channel in (("manager", "acp"), ("agent", "http"), ("agent", "mcp")):
            for panel in ("overview", "interventions", "impact", "risk"):
                result = self.server.request(
                    user, "decisions", {"panel": panel}, channel=channel
                )
                self.assertNotRegex(
                    json.dumps(result), r"(?i)bemsid|SIM-P[0-9]+|reports"
                )
            with self.rejected(403):
                self.server.request(
                    user,
                    "decisions",
                    {"panel": "interventions", "q": "SIM-P401"},
                    channel=channel,
                )
            for op in ("reasons", "results", "audit", "submit"):
                with self.rejected(403):
                    self.server.request(
                        user, op, channel=channel, write_authorized=True
                    )
        for question in (
            "interventions at minute 479",
            "at close interventions",
            "forecast risk as of 14:00",
            "delete a plan",
        ):
            with self.rejected(400):
                self.read("agent", "guide", question=question)
        self.assertIn(
            "minute 360",
            self.read("agent", "guide", question="interventions")["answer"],
        )

    def test_durable_reasons_scoped_reads_and_reference_only_changes(self):
        original = self.read("manager", "dispatch")
        cmd = self.command(0)
        receipt = self.post("worker", cmd)
        self.assertEqual(receipt, dict(serial=1, version=1, replayed=False))
        self.assertTrue(self.post("worker", cmd)["replayed"])
        with self.rejected(409, "idempotency_conflict"):
            self.post("worker", cmd | {"event": REPORT | {"note": "changed"}})
        with self.rejected(409, "review_changed"):
            self.post("worker2", self.command(0, REPORT | {"job": "A00-0180"}))
        reopened = Service(Ledger(self.store.path), self.model, GRANTS, self.clock)
        for name in ("worker", "worker2", "supervisor", "supply", "manager"):
            table = reopened.request(name, "reasons")["data"]
            self.assertEqual(len(table["items"]), 1)
            case = table["items"][0]
            self.assertEqual(case["routed_to"], ["Fulfillment"])
            self.assertIn("never excuse", case["reason"])
            posting = case["history"][0]
            self.assertEqual(posting["note"], REPORT["note"])
            self.assertEqual(posting["recorded"], stamp(self.at))
            self.assertEqual(posting["observed_minute"], 340)
        for name in ("qa", "me", "ie", "quality"):
            self.assertEqual(self.read(name, "reasons")["items"], [])
        row = self.read("supervisor", "decisions", q="A14-0001")["page"]["items"][0]
        self.assertEqual(row["reports"][0]["id"], 1)
        self.assertEqual(row["evidence"]["source"], "Synthetic support log")
        self.assertEqual(self.read("manager", "dispatch"), original)
        self.assertEqual(self.read("qa", "changes", after="1")["items"], [])
        page = self.read("agent", "changes", after=1)
        self.assertEqual(len(page["items"]), 1)
        self.assertEqual(page["items"][0]["topic"], "reason.report")
        self.assertEqual(
            self.read("agent", "changes", after=page["next_cursor"])["items"], []
        )
        for channel in (
            self.read("manager", "audit"),
            page,
            self.read("manager", "decisions"),
        ):
            self.assertNotIn(REPORT["note"], json.dumps(channel))

    def test_only_trusted_assignment_and_past_observation(self):
        for who in ("worker2", "qa", "review", "me"):
            with self.rejected(403):
                self.post(who, self.command(0))
        with self.rejected(403, "trusted_write_required"):
            self.server.request("worker", "submit", self.command(0))
        with self.rejected(409, "future_observation"):
            self.post("worker", self.command(0, REPORT | {"observed_minute": 361}))
        with self.rejected(409, "opening_unavailable"):
            self.post("worker", self.command(0, REPORT | {"opening": "quiet"}))
        for event in (
            {"opening": "late"},
            {"at": "late"},
            {"by": "Manager"},
            {"person": "SIM-P461"},
            {"minutes": 999},
            {"role": "manager"},
        ):
            with self.rejected(400):
                self.post("worker", self.command(0, REPORT | event))
        for arg in (dict(epoch=2), dict(plan_id="different"), dict(epoch=True)):
            with self.rejected(409):
                self.post("worker", self.command(0, **arg))
        self.assertEqual(self.read("worker", "reasons")["version"], 0)
        old = self.command(0)
        self.close()
        with self.rejected(409):
            self.post("worker", old)
        # A report after the shift needs the old published assignment.
        with self.rejected(403):
            self.post("worker", self.command(0))
        self.post("worker", self.command(0, REPORT | dict(opening="busy")))
        log = self.read("manager", "reasons")["items"][0]
        self.assertEqual(log["opening"], "busy")
        self.assertEqual(log["history"][0]["recorded"], stamp(self.at))
        self.assertEqual(
            self.read("supervisor", "decisions", q=REPORT["job"])["page"]["items"][0][
                "reports"
            ],
            [],
        )

    def test_missing_and_search_never_transfer_to_excused_minutes(self):
        self.post(
            "worker", self.command(0, REPORT | dict(cause="missing", release="partial"))
        )
        self.post("worker", self.command(1, REPORT | dict(cause="search")))
        self.post("worker", self.command(2))
        self.assertEqual(
            [x["cause"] for x in self.read("me", "reasons")["items"]], ["missing"]
        )
        self.assertEqual(self.read("ie", "reasons"), self.read("me", "reasons"))
        self.assertEqual(
            [x["cause"] for x in self.read("supply", "reasons")["items"]],
            ["material", "search"],
        )
        self.close()
        for version, (user, key) in enumerate(
            [("me", 1), ("ie", 1), ("supply", 2), ("supply", 3)], 3
        ):
            cmd = self.command(
                version, dict(action="confirm", id=key, note="Evidence acknowledged")
            )
            self.post(user, cmd)
            self.assertTrue(self.post(user, cmd)["replayed"])
        for case in self.read("review", "reasons")["items"]:
            self.assertEqual((case["state"], case["relieved"]), ("Feedback only", 0))
            with self.rejected(400):
                self.post(
                    "review",
                    self.command(
                        7, dict(action="approve", id=case["id"], note="Invalid")
                    ),
                )
        results = self.read("manager", "results")
        self.assertEqual(results["original"], results["adjusted"])

    def test_independent_review_after_close_and_reversal(self):
        self.post(
            "worker",
            self.command(0, REPORT | dict(cause="inspection", reference="SIM-INSPECT")),
        )
        check = self.command(
            1, dict(id=1, action="confirm", note="Reviewed inspection record")
        )
        with self.rejected(403):
            self.post("supply", check)
        self.post("quality", check)
        approve = dict(id=1, action="approve", note="Independent decision")
        with self.rejected(400):
            self.post("review", self.command(2, approve))
        self.close()
        baseline = self.read("manager", "results")["original"]
        cmd = self.command(2, approve)
        for who in ("worker", "quality"):
            server = Service(
                self.store, self.model, {who: Grant("reviewer")}, self.clock
            )
            with self.rejected(403, "independent_actor_required"):
                server.request(who, "submit", cmd, write_authorized=True)
        self.post("review", cmd)
        self.assertTrue(self.post("review", cmd)["replayed"])
        scored = self.read("manager", "results")
        self.assertEqual(scored["original"], baseline)
        self.assertEqual(scored["adjusted"]["E"] - baseline["E"], 90)
        self.assertEqual(scored["adjusted"]["B"], baseline["B"])
        self.assertEqual(self.read("qa", "results")["adjusted"]["E"], 0)
        self.post("review", self.command(3, approve | dict(action="reverse")))
        self.assertEqual(self.read("manager", "results")["adjusted"], baseline)
        self.assertEqual(
            self.read("worker2", "reasons")["items"][0]["state"], "Reversed"
        )

    def test_two_writers_same_token_and_competing_transactions(self):
        barrier = Barrier(2)

        def concurrent(pair):
            user, cmd = pair
            barrier.wait(timeout=6)
            try:
                return self.post(user, cmd)["replayed"]
            except Error as exc:
                return exc.code

        with ThreadPoolExecutor(max_workers=2) as pool:
            req = ("worker", self.command(0))
            self.assertCountEqual(list(pool.map(concurrent, [req, req])), [True, False])
            one = ("supervisor", self.command(1, REPORT | dict(cause="search")))
            two = ("worker2", self.command(1, REPORT | dict(job="A14-1740")))
            self.assertCountEqual(
                list(pool.map(concurrent, [one, two])), [False, "review_changed"]
            )
        self.assertEqual(self.read("manager", "reasons")["version"], 2)
        self.assertEqual(len(self.read("agent", "changes", after=1)["items"]), 2)

    def test_failure_in_audit_or_outbox_rolls_back_entire_action(self):
        for name in ("audit", "event"):
            with patch.object(
                Ledger, name, side_effect=sqlite3.OperationalError("unavailable")
            ):
                with self.rejected(503):
                    self.post("worker", self.command(0))
            self.assertEqual(self.read("supervisor", "reasons")["version"], 0)
            self.assertEqual(self.read("agent", "changes", after=1)["items"], [])
        self.post("worker", self.command(0))
        for name in ("publications", "reason_events", "access_log", "outbox"):
            with (
                self.assertRaises(sqlite3.IntegrityError),
                self.store.session(write=True) as db,
            ):
                db.execute(f"DELETE FROM {name}")
        with self.store.session(write=True) as db:
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("UPDATE reason_events SET actor='manager'")
        self.assertEqual(self.read("supervisor", "reasons")["version"], 1)

    def test_late_or_unverified_candidates_never_displace_board(self):
        self.assertTrue(self.publish("busy", 1)["reused"])
        self.assertEqual(self.read("manager", "status")["rows"], 390)
        for changes in ({"through": "2030-12-31T01:00+00:00"}, {"revision": "other"}):
            marks = checkpoints(self.model, "busy")
            marks["availability"].update(changes)
            with self.rejected(409, "inconsistent_source_cut"):
                worker.promote(self.store, self.model, "busy", marks, 1, self.clock)
        with self.rejected(409, "not_current_shift"):
            self.publish("late", 1)
        with patch.object(
            worker, "fixture", side_effect=ValueError("Broken verification")
        ):
            with self.assertRaises(ValueError):
                self.publish("busy", 1)
        with self.rejected(409, "frozen_shift"):
            self.publish("busy", 0)
        self.assertEqual(self.server.request("manager", "dispatch")["publication"], 1)
        self.assertEqual(len(self.read("manager", "changes")["items"]), 1)
        rejected = [
            r
            for r in self.read("manager", "audit")["items"]
            if r["operation"] == "reject"
        ]
        self.assertEqual(len(rejected), 5)
        self.at = self.proofs["late"]["cut"]
        with self.rejected(409):
            self.publish("busy", 1)
        self.assertFalse(self.read("manager", "status")["current"])
        with self.rejected(503, "dispatch_expired"):
            self.read("supervisor", "dispatch")

    def test_recovery_requires_reverification_and_retains_history(self):
        self.post("worker", self.command(0))
        self.close()
        self.assertEqual(
            self.read("manager", "decisions")["fleet"]["history"][-1]["total"], None
        )
        result = worker.withdraw(self.store, self.model, 2, self.clock)
        self.assertEqual(result["epoch"], 3)
        self.assertFalse(result["dispatch"])
        status = self.server.request("manager", "status")
        self.assertEqual(status["status"], "withdrawn")
        self.assertEqual(status["data"]["previous"], result["previous"])
        self.assertTrue(result["previous"]["historical_only"])
        self.assertEqual(
            result["previous"]["plan_id"], self.model.row("busy")["plan_id"]
        )
        for op in ("dispatch", "decisions", "reasons", "results", "guide", "submit"):
            with self.rejected(503, "dispatch_withdrawn"):
                self.server.request("manager", op, write_authorized=True)
        with self.rejected(409):
            self.publish("late", 2)
        self.assertFalse(self.publish("late", 3)["reused"])
        self.assertEqual(self.server.request("manager", "dispatch")["publication"], 4)
        self.assertEqual(self.read("worker", "reasons")["version"], 1)
        self.assertEqual(
            [x["topic"] for x in self.read("agent", "changes")["items"]],
            [
                "plan.published",
                "reason.report",
                "plan.published",
                "plan.withdrawn",
                "plan.published",
            ],
        )
        self.at = self.proofs["busy"]["cut"]
        with self.rejected(409, "publication_would_reverse_time"):
            self.publish("busy", 4)
        with self.rejected(503, "dispatch_future"):
            self.read("manager", "dispatch")

    def test_race_with_shift_rollover_discards_response_and_write(self):
        past = self.proofs["busy"]["until"]
        with patch.object(self.server, "clock", side_effect=[self.at, past]):
            with self.rejected(409, "publication_window_changed"):
                self.read("supervisor", "dispatch")
        with patch.object(self.server, "clock", side_effect=[self.at, self.at, past]):
            with self.rejected(409, "observation_changed"):
                self.post("worker", self.command(0))
        self.assertEqual(self.read("worker", "reasons")["version"], 0)
        slow = service.dispatch

        def rolled(*args):
            data = slow(*args)
            self.close()
            return data

        with patch.object(service, "dispatch", rolled):
            with self.rejected(409, "publication_changed"):
                self.read("supervisor", "dispatch")
        self.assertEqual(self.server.request("manager", "status")["scene"], "late")

    def test_no_implicit_db_creation_or_corrupt_evidence(self):
        name = self.store.path.with_name("absent.db")
        other = Service(Ledger(name), self.model, GRANTS, self.clock)
        with self.rejected(503):
            other.request("manager", "status")
        self.assertFalse(name.exists())
        other.store.initialize()
        with self.rejected(503, "no_publication"):
            other.request("manager", "dispatch")
        with self.store.session(write=True) as db:
            # Simulate an incomplete external import, without altering history.
            db.execute(
                "INSERT INTO publications SELECT 2,kind,plan,scene,at,document,'wrong' FROM publications"
            )
        with self.rejected(503, "unverified_publication"):
            self.read("manager", "dispatch")
        with other.store.session(write=True) as db:
            db.execute("PRAGMA user_version=99")
        with self.rejected(503):
            other.request("manager", "status")

    def http(
        self,
        expected,
        path="/api/v1/status",
        *,
        user="manager",
        method="GET",
        payload=None,
        allow=False,
        **headers,
    ):
        body = (
            payload
            if type(payload) is bytes
            else json.dumps(payload).encode()
            if payload is not None
            else b""
        )
        url, _, query = path.partition("?")
        env = {
            "REQUEST_METHOD": method,
            "PATH_INFO": url,
            "SCRIPT_NAME": "/apps/fgi-service",
            "QUERY_STRING": query,
            "REMOTE_USER": user,
            "fgi.write_authorized": allow,
            "wsgi.input": BytesIO(body),
            "CONTENT_TYPE": "application/json",
            "CONTENT_LENGTH": str(len(body)),
        } | headers
        response = []
        result = b"".join(
            self.app(env, lambda status, meta: response.append((status, dict(meta))))
        )
        status, meta = response[0]
        self.assertEqual(int(status.split()[0]), expected, (path, result[:200]))
        self.assertEqual(meta["Cache-Control"], "private, no-store")
        self.assertEqual(int(meta["Content-Length"]), len(result))
        self.assertNotIn("Access-Control-Allow-Origin", meta)
        return json.loads(result)

    def test_separate_connect_api_mount(self):
        """Exercise the handoff routes after a trusted host separates the mount."""
        ui = "https://connect.example.org/site/fgi/"
        root = "https://connect.example.org/site/fgi-api/"
        mount = urlsplit(root).path.rstrip("/")

        def get(route, expected=200, user="qa"):
            target = urlsplit(urljoin(root, route))
            self.assertEqual(target.netloc, urlsplit(ui).netloc)
            self.assertTrue(target.path.startswith(mount + "/"))
            return self.http(
                expected, target.path[len(mount) :], user=user, SCRIPT_NAME=mount
            )

        status = "api/v1/status"
        dispatch = "api/v1/outlook/dispatch"
        self.assertNotEqual(urljoin(ui, status), urljoin(root, status))
        get(status, 401, user=None)
        get(dispatch, 403, user="unknown")
        head = get(status)
        self.assertEqual(head["status"], "current")
        board = get(dispatch)
        for field in ("publication", "plan_id", "revision", "forecast_revision"):
            self.assertEqual(board[field], head[field])
        rows = board["data"]["assignments"]
        self.assertEqual(len(rows), 9)
        self.assertEqual({r["team"] for r in rows}, {"qa"})
        self.assertEqual(len(get(dispatch, user="manager")["data"]["assignments"]), 390)
        worker.withdraw(self.store, self.model, head["publication"], self.clock)
        self.assertEqual(get(status)["status"], "withdrawn")
        get(dispatch, 503)

    def test_wsgi_grants_cannot_come_from_payload_or_browser_headers(self):
        for endpoint in ("/agents", "/ping", "/api/v1/status", "/api/v1/reasons"):
            self.http(
                401,
                endpoint,
                user=None,
                HTTP_REMOTE_USER="manager",
                HTTP_X_USER="manager",
            )
        self.http(403, user="unknown", HTTP_AUTHORIZATION="Bearer dummy")
        self.http(403, "/api/v1/audit", user="supervisor", HTTP_REMOTE_USER="manager")
        self.http(400, "/api/v1/outlook/dispatch?scene=busy")
        self.http(400, "/api/v1/outlook/decisions?panel=overview&panel=risk")
        self.http(405, "/api/v1/status", method="POST")
        self.http(404, "/api/v1/publish", method="POST")
        command = self.command(0)
        path = "/api/v1/reasons"

        def send(status, payload=command, **kwargs):
            return self.http(
                status, path, user="worker", method="POST", payload=payload, **kwargs
            )

        send(403, HTTP_FGI_WRITE_AUTHORIZED="true")
        send(403, allow=1)
        send(415, allow=True, CONTENT_TYPE="text/plain")
        send(411, allow=True, CONTENT_LENGTH="")
        send(413, allow=True, CONTENT_LENGTH="8193")
        send(400, allow=True, HTTP_TRANSFER_ENCODING="chunked")
        for raw in (
            b'{"key":1,"key":2}',
            b'{"a":{"by":1,"by":2}}',
            b'{"a":NaN}',
            b"[]",
            b"null",
        ):
            send(400, raw, allow=True)
        self.assertEqual(send(200, allow=True)["data"]["serial"], 1)
        self.assertTrue(send(200, allow=True)["data"]["replayed"])
        self.assertEqual(self.http(200, path, user="supervisor")["data"]["version"], 1)
        self.assertEqual(self.http(200, "/api/v1/status")["contract"], "fgi-service-v1")
        logs = self.http(200, "/api/v1/audit")["data"]["items"]
        self.assertTrue(any(r["role"] == "none" and r["status"] == 401 for r in logs))
        self.assertNotIn("dummy", json.dumps(logs))

    def test_sync_plain_guide_only(self):
        part = {"content": "Forecast risk A29"}

        def call(status, parts, **args):
            return self.http(
                status,
                "/runs",
                method="POST",
                user="agent",
                payload={
                    "agent_name": "fgi-guide",
                    "input": [{"parts": parts}],
                    **args,
                },
            )

        ok = call(200, [part])
        self.assertIn("P90", ok["output"][0]["parts"][0]["content"])
        self.assertIn(
            self.model.row("busy")["plan_id"], ok["output"][0]["parts"][0]["content"]
        )
        for parts in (
            [part, part],
            [],
            [part | {"content_url": "file:example"}],
            [part | {"content_encoding": "base64"}],
            [part | {"content_type": "text/html"}],
        ):
            self.assertIn("message", call(400, parts))
        for opts in (
            dict(mode="stream"),
            dict(session_id="fake"),
            dict(role="manager"),
            dict(agent_name="other"),
        ):
            call(400, [part], **opts)
        self.http(403, "/agents", user="supervisor")
