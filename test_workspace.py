import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from operations import fixture, grade, snapshot
from worklog import Conflict
from workspace import App, Handler, schema


class DeskNavigationTest(unittest.TestCase):
    def test_client_switches_desks_before_response_finishes(self):
        for phase, error in (
            ("headers", ConnectionResetError),
            ("body", BrokenPipeError),
            ("body", ConnectionAbortedError),
        ):
            with self.subTest(phase=phase, error=error):
                handler = Mock(close_connection=False)
                writer = (
                    handler.end_headers if phase == "headers" else handler.wfile.write
                )
                writer.side_effect = error
                Handler.send(handler, {"items": []})
                self.assertTrue(handler.close_connection)
                handler.send_response.assert_called_once_with(200)
                writer.assert_called_once()
                handler.log_error.assert_called_once_with(
                    "Client disconnected during response"
                )
                if phase == "headers":
                    handler.wfile.write.assert_not_called()

    def test_other_errors_still_propagate(self):
        handler = Mock(close_connection=False)
        handler.wfile.write.side_effect = OSError("unrelated write error")
        with self.assertRaisesRegex(OSError, "unrelated write error"):
            Handler.send(handler, b"data")
        self.assertFalse(handler.close_connection)
        handler.log_error.assert_not_called()


class WorkspaceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.app = App(Path(cls.tmp.name) / "test.db")
        cls.data = cls.app.data
        cls.rev = cls.data["revision"]

    def test_snapshot(self):
        self.assertEqual(snapshot(), self.data)
        self.assertIsNone(self.data["penalty"])
        self.assertEqual(len(self.data["jobs"]), 144)
        self.assertEqual(sum(j["reason"] is not None for j in self.data["jobs"]), 29)
        self.assertEqual(sum(bool(r["finish"]) for r in self.data["fleet"]), 5)
        rows = self.app.read("/api/v1/dispatch", {})["items"]
        self.assertEqual(len(rows), 52)
        self.assertTrue(
            all(
                r["crew"] and not r["reason"] and r["status"] == "This shift"
                for r in rows
            )
        )
        self.assertEqual(sum(r["protected"] for r in rows), 2)
        mine = self.app.read("/api/v1/dispatch", dict(person="Alex Morgan"))["items"]
        self.assertTrue(mine)
        self.assertTrue(all("Alex Morgan" in r["crew"] for r in mine))

    def test_source_isolation(self):
        safe = self.app.read("/api/v1/customer", {})
        self.assertEqual(safe["revision"], self.rev)
        self.assertEqual(set(safe), {"fleet", "revision", "cutoff", "synthetic"})
        self.assertTrue(
            all(
                set(a) == {"id", "goal", "finish", "open", "blocked"}
                for a in safe["fleet"]
            )
        )
        self.assertNotIn("Alex Morgan", json.dumps(safe))
        self.assertIn("/api/v1/jobs/{id}", schema()["paths"])
        with self.assertRaises(KeyError):
            self.app.write("/api/v1/dispatch", {})

    def test_scores(self):
        def row(b, e, p, x, s):
            return dict(B=b, E=e, P=p, X=x, S=s)

        self.assertEqual(grade([row(100, 0, 50, 10, 10)]), 55.0)
        self.assertEqual(grade([row(100, 10, 90, 20, 0)]), 100)
        self.assertIsNone(grade([row(50, 50, 0, 0, 0)]))
        self.assertIsNone(grade([row(50, 0, None, 0, 0)]))
        self.assertIsNone(grade([]))
        self.assertEqual(grade([row(100, 0, 100, 0, 0), row(900, 0, 0, 0, 0)]), 10)
        with self.assertRaises(ValueError):
            grade([row(50, 20, 31, 0, 0)])
        self.assertEqual(self.data["trend"][-1]["score"], 89.3)

    def test_scenario_isolation(self):
        c, labels, parts = fixture()
        result = snapshot(c, labels, parts)
        self.assertFalse(c.receipts)
        self.assertFalse(any("scenario" in p for p in parts))
        for p in result["parts"]:
            s = p["scenario"]
            self.assertTrue(s["verified"])
            self.assertEqual(s["protected_kept"], 2)
            self.assertEqual(s["coverage"], 6)
            self.assertIn(p["job"], s["newly_placed"])
            self.assertIsNone(self.app.net.fleet[p["aircraft"]]["finish"])
        self.assertEqual(
            self.app.net.parts["PK-317"]["scenario"]["moved_later"],
            ["AC-210", "AC-212"],
        )
        self.assertIsNone(self.app.net.parts["PK-441"]["eta"])

    def test_graph_and_agent(self):
        q = self.app.write("/api/v1/ask", dict(question="Why WO-4111?"))
        self.assertIn("PK-108", q["links"])
        self.assertEqual(q["revision"], self.rev)
        path = self.app.read("/api/v1/jobs/WO-4111", {})["causes"][0]["path"]
        self.assertEqual(
            path, ["WO-4111", "WO-4109", "WO-4107", "WO-4104", "WO-4101", "PK-108"]
        )
        self.assertIn("PK-108", self.app.net.ask("Why?", q["context"])["answer"])
        self.assertEqual(
            self.app.net.ask("Which part?", q["context"])["context"], "PK-108"
        )
        self.assertIn(
            "AC-210", self.app.net.ask("What if PK-317 arrived now?")["answer"]
        )
        self.assertIn("unearned", self.app.net.ask("Systems score")["answer"])
        self.assertIn("No matching", self.app.net.ask("AC-999")["answer"])
        with self.assertRaises(ValueError):
            self.app.net.ask(" " * 30)
        packet = dict(
            agent_name="fgi-guide", input=[dict(parts=[dict(content="WO-4111")])]
        )
        self.assertIn(
            "PK-108",
            self.app.write("/runs", packet)["output"][0]["parts"][0]["content"],
        )
        with self.assertRaises(ValueError):
            self.app.write("/runs", dict(packet, mode="stream"))

    def test_feedback_lifecycle(self):
        p = dict(
            revision=self.rev,
            job="WO-4111",
            kind="Precedence",
            related="WO-4100",
            actor="Reporter",
            note="Investigate dependency",
        )
        for bad in [
            dict(related="WO-4111"),
            dict(job="unknown"),
            dict(note=" "),
            dict(revision="old"),
        ]:
            with self.assertRaises(ValueError):
                self.app.log.append({**p, **bad})
        current = self.app.log.append(p)
        observed = current.copy()
        for step in (
            "In review",
            "Needs detail",
            "Reported",
            "In review",
            "Accepted",
            "Closed",
        ):
            current = self.app.write(
                "/api/v1/reviews",
                dict(
                    current,
                    state=step,
                    actor="Reviewer",
                    note="Review note",
                    revision=self.rev,
                ),
            )
        with self.assertRaises(Conflict):
            self.app.log.append(
                dict(
                    observed,
                    state="In review",
                    actor="Reviewer",
                    note="Stale",
                    revision=self.rev,
                )
            )
        with self.assertRaises(ValueError):
            self.app.log.append(
                dict(
                    current,
                    state="Accepted",
                    actor="Reviewer",
                    note="Invalid",
                    revision=self.rev,
                )
            )
        ticket = self.app.log.tickets()[0]
        self.assertEqual(ticket["owner"], "Manufacturing engineering")
        self.assertEqual(
            ticket["recipients"],
            ["Manufacturing engineering", "Industrial engineering"],
        )
        self.assertEqual(ticket["evidence"]["related_work"]["soi"], p["related"])
        self.assertEqual(len(ticket["history"]), 7)
        self.assertEqual(self.app.log.events(current["version"]), [])
        self.app.log.append(dict(p, kind="Duration"))
        reopened = App(self.app.log.path)
        self.assertEqual(reopened.log.tickets()[0]["owner"], "Industrial engineering")
        self.assertEqual(reopened.data, self.data)

    def test_review_follows_closed_job_without_backdating(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "issues.db"
            day = App(path)
            fact = day.net.jobs["WO-4103"]
            source = day.data["frozen"]
            ticket = day.log.append(
                dict(
                    job=fact["id"],
                    kind="Precedence",
                    related="WO-4100",
                    relation="Remove predecessor",
                    note="Check the sequence.",
                    actor=fact["crew"][0],
                    revision=day.data["revision"],
                )
            )
            second = App(path, shift="second")
            self.assertIn(fact["id"], second.data["completed"])
            reviews = second.read("/api/v1/reviews", {})
            self.assertEqual(len(reviews), 1)
            row = reviews[0]
            self.assertTrue(row["carried"])
            self.assertEqual(row["origin"]["plan_id"], source["id"])
            self.assertEqual(row["origin"]["credit_date"], "2031-03-18")
            self.assertEqual(row["origin"]["shift_number"], 1)
            self.assertEqual(row["evidence"]["parents"], ["WO-4100"])
            self.assertEqual(row["evidence"]["line_number"], "0201")
            self.assertEqual(row["evidence"]["minutes"], fact["minutes"])

            def reply(app, last, state):
                return app.log.append(
                    dict(
                        last,
                        actor="Engineer",
                        note="Follow up",
                        revision=app.data["revision"],
                        state=state,
                    )
                )

            reviewed = reply(second, ticket, "In review")
            self.assertEqual(day.log.tickets()[0]["state"], "Reported")
            self.assertFalse(day.log.tickets()[0]["carried"])
            self.assertEqual(day.log.events(ticket["version"]), [])
            for stale in (ticket, reviewed, dict(ticket, version=True)):
                with self.assertRaises(Conflict):
                    reply(day, stale, "Accepted")
            night = App(path, shift="night")
            accepted = reply(night, reviewed, "Accepted")
            events = night.log.events(ticket["version"])
            self.assertEqual([e["shift_number"] for e in events], [2, 3])
            self.assertEqual(events[-1]["credit_date"], "2031-03-19")
            self.assertEqual(second.log.tickets()[0]["state"], "In review")
            following = App(path, shift="following")
            reply(following, accepted, "Closed")
            closed = App(path, shift="following").log.tickets()[0]
            self.assertEqual(len(closed["history"]), 4)
            self.assertEqual(closed["state"], "Closed")
            self.assertEqual(closed["evidence"], row["evidence"])
            self.assertEqual(day.data["frozen"], source)
            self.assertEqual(day.net.jobs["WO-4103"]["parents"], ["WO-4100"])
            self.assertEqual(day.data, App(path).data)

    def test_handoff_guards(self):
        def post(k, s, v=0, actor=None):
            person = actor or self.app.net.jobs[k]["crew"][0]
            return self.app.log.handoff(
                dict(job=k, actor=person, state=s, version=v, revision=self.rev)
            )["version"]

        done = "Completion reported"
        ack = "Acknowledged"
        with self.assertRaises(ValueError):
            post("WO-4101", ack, actor="Shift lead")
        with self.assertRaises(ValueError):
            post("WO-4100", done)
        with self.assertRaises(ValueError):
            post("WO-4100", ack, actor="Other")
        v = post("WO-4103", ack)
        with self.assertRaises(Conflict):
            post("WO-4103", done, v)
        with self.assertRaises(Conflict):
            post("WO-4103", ack)
        p = post("WO-4100", done, post("WO-4100", ack))
        child = post("WO-4103", done, v)
        with self.assertRaises(Conflict):
            post("WO-4100", ack, p)
        post("WO-4103", ack, child)
        post("WO-4100", ack, p)
        self.assertEqual(len(self.app.log.handoffs()), 6)
        self.assertEqual(self.data["revision"], self.rev)

    def test_reference_summary(self):
        summary = self.app.read("/api/v1/reference", {"scene": "initial"})
        self.assertFalse(summary["attached"])
        self.assertEqual(summary["receipt"]["open"], 50000)
        self.assertEqual(summary["receipt"]["penalty"], 6040740)
        self.assertEqual(set(summary["timing"]), {"full", "delta", "reuse"})
        self.assertNotIn("display_timing", summary)
        self.assertFalse(summary["readiness"]["measured_display"])
        for field in ("passed", "slowest_display_s", "slowest_scene", "slowest_mode"):
            self.assertIsNone(summary["readiness"][field])
        current = self.app.read(
            "/api/v1/reference", {"sample": "current", "scene": "quiet"}
        )
        self.assertEqual(current["receipt"]["shift"]["shift_number"], 3)
        self.assertEqual(current["receipt"]["next_shift"], 365)
        self.assertEqual(len(current["display_timing"]["full"]), 4)
        clock = current["readiness"]
        self.assertTrue(clock["measured_display"])
        self.assertEqual(clock["passed"], clock["ordinary_paths"])
        self.assertEqual(clock["ordinary_paths"], 15)
        self.assertEqual(clock["limit_s"], 900)
        self.assertEqual(clock["fallbacks"], 2)
        self.assertLessEqual(clock["slowest_display_s"], clock["limit_s"])
        self.assertLessEqual(clock["slowest_display_s"], clock["slowest_forecast_s"])
        peak = self.app.read(
            "/api/v1/reference", {"sample": "current", "scene": clock["slowest_scene"]}
        )
        self.assertTrue(peak["receipt"]["ordinary"])
        self.assertEqual(
            clock["slowest_display_s"], peak["timing"][clock["slowest_mode"]][0]
        )
        for mode, value in current["pull_timing"].items():
            self.assertLessEqual(0, value)
            self.assertLessEqual(value, current["display_timing"][mode][0])
        self.assertFalse(current["attached"])
        with self.assertRaisesRegex(ValueError, "sample"):
            self.app.read("/api/v1/reference", {"sample": "made-up"})
        fallback = self.app.read("/api/v1/reference", {"scene": "fallback"})
        self.assertCountEqual(fallback["fallback_paths"], ["delta", "reuse"])
        with self.assertRaisesRegex(ValueError, "attached"):
            self.app.read("/api/v1/reference/board", {"scene": "initial"})
        with self.assertRaisesRegex(ValueError, "attached"):
            self.app.read("/api/v1/reference/board", {"scene": "../initial"})
        with self.assertRaises(ValueError):
            self.app.read("/api/v1/reference", {"scene": "invalid"})

    def test_precedence_proposals(self):
        with TemporaryDirectory() as tmp:
            app = App(Path(tmp) / "proposals.db")
            p = dict(
                kind="Precedence",
                job="WO-4100",
                related="WO-4103",
                relation="Add predecessor",
                actor="Crew",
                note="Test",
                revision=self.rev,
            )
            with self.assertRaisesRegex(ValueError, "cycle"):
                app.log.append(p)
            with self.assertRaisesRegex(ValueError, "direct"):
                app.log.append(dict(p, relation="Remove predecessor"))
            app.log.append(
                dict(p, job="WO-4103", related="WO-4100", relation="Remove predecessor")
            )
            self.assertEqual(app.log.tickets()[0]["relation"], "Remove predecessor")
            app.log.append(dict(p, kind="Duration", observed=115))
            self.assertEqual(app.log.tickets()[0]["variance"], 25)
            with self.assertRaises(ValueError):
                app.log.append(dict(p, kind="Duration", observed=-1))
            self.assertEqual(app.net.jobs["WO-4103"]["parents"], ["WO-4100"])
