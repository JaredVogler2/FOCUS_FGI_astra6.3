"""Rehearse the private handoff without using a gateway or accepting a model answer."""

from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from migration.kit import ask_focus_eval as exercise
from workspace import App


ROOT = Path(__file__).resolve().parent
VERSIONS = ("plan_id", "revision", "forecast_revision", "availability_revision")


class EvidenceExamples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.app = App(Path(temp.name) / "handoff.sqlite")

    def ask(self, question, context="outlook:busy", **kwargs):
        reply = self.app.write(
            "/api/v1/ask", dict(question=question, context=context, **kwargs)
        )
        self.assertTrue(
            {"answer", "context", "source", "revision", "asof", "links"} <= reply.keys()
        )
        return reply

    def read(self, path="", scene="busy", **kwargs):
        return self.app.read("/api/v1/outlook" + path, dict(scene=scene, **kwargs))

    def test_selected_job_and_supplier_dates_agree_with_published_evidence(self):
        opening = deepcopy(self.read("/dispatch"))
        plan = self.read()
        self.assertEqual(plan["plan_id"], opening["id"])
        self.assertEqual(plan["cutoff"], "2031-01-02T06:00-05:00")

        answer = self.ask("What is blocking A13-0142?")
        job = self.read("/job", key="A13-0142")
        self.assertEqual(job["node"]["state"], "Conditional forecast")
        self.assertEqual(job["node"]["soi"], "A13-0142")
        (parent,) = job["predecessors"]
        self.assertEqual((parent["soi"], parent["line_number"]), ("A13-0141", "0013"))
        self.assertTrue(job["conditions"]["conditional"])
        (part,) = job["conditions"]["parts"]
        self.assertEqual(part["soi"], parent["soi"])
        self.assertEqual(part["impact"], "SIM-IMPACT")
        self.assertEqual(part["part"], "SIM-PART")
        self.assertEqual(part["ecd"], "2031-01-02T12:00+00:00")
        self.assertIsNone(part["actual_arrival"])
        self.assertTrue(part["restricted"])
        self.assertEqual(answer["links"], ["A13"])
        self.assertTrue({"A13-0142", "A13-0141"} <= set(answer["jobs"]))
        for fact in (part["part"], part["impact"], "07:00 ET", "conditional forecast"):
            self.assertIn(fact, answer["answer"])

        cap = self.ask("Fleet plan busy ECD cap")
        parts = self.read("/parts", impact="SIM-LONG")
        (valve,) = [
            p for p in parts["availability"]["parts"] if p["impact"] == "SIM-LONG"
        ]
        self.assertEqual((valve["soi"], valve["line"]), ("A29-0141", "0029"))
        self.assertEqual(valve["part"], "SIM-VALVE")
        self.assertEqual(valve["ecd"], "2031-02-12")
        self.assertEqual(valve["used_at"], "2031-01-23T11:00+00:00")
        self.assertNotEqual(valve["used_at"], valve["scheduled"])
        self.assertIsNone(valve["actual_arrival"])
        self.assertTrue(valve["restricted"] and valve["capped"])
        self.assertEqual(cap["jobs"], [valve["soi"]])
        for fact in (valve["ecd"], "2031-01-23 06:00 ET", "3-week cap"):
            self.assertIn(fact, cap["answer"])

        for result in (answer, job, cap, parts):
            for field in VERSIONS:
                self.assertTrue(plan[field])
                self.assertEqual(result[field], plan[field], field)
        for reply in (answer, cap):
            self.assertEqual(reply["asof"], plan["cutoff"])
        self.assertTrue(
            {"A13-0141", "A13-0142", "A29-0141"}.isdisjoint(
                a["job"] for a in opening["assignments"] + opening["appointments"]
            )
        )
        self.assertEqual(self.read("/dispatch"), opening)

    def test_part_revision_and_arrival_do_not_rewrite_the_earlier_evidence(self):
        def valve(scene):
            data = self.read("/parts", scene, impact="SIM-LONG")
            parts = data["availability"]["parts"]
            self.assertEqual(len(parts), 2)
            (part,) = [p for p in parts if p["impact"] == "SIM-LONG"]
            (job,) = [j for j in data["effect"]["items"] if j["key"] == part["soi"]]
            self.assertFalse(job["committed"])
            return part, job

        first = deepcopy(valve("busy"))
        later, waiting = valve("late")
        self.assertEqual(later["ecd"], "2031-01-10")
        self.assertFalse(later["capped"])
        self.assertTrue(later["restricted"])
        self.assertIsNone(later["actual_arrival"])
        for item in (first[1], waiting):
            self.assertIn("A29 · open review", item["holds"])
        arrived, _ = valve("removal")
        self.assertEqual(arrived["actual_arrival"], "2031-01-03T02:30+00:00")
        self.assertFalse(arrived["restricted"])
        self.assertIsNone(arrived["used_at"])
        self.assertEqual(valve("busy"), first)

    def test_as_of_does_not_leak_close_or_later_arrival(self):
        question = "Has PK-108 arrived?"
        before = self.ask(question, "", elapsed=464)
        after = self.ask(question, "", elapsed=465)
        self.assertIn("Actual arrival is unconfirmed", before["answer"])
        self.assertIn("The opening plan stays fixed", after["answer"])
        self.assertEqual(self.ask(question, "", elapsed=464), before)
        progress = self.ask("Shift progress minute 465")
        self.assertIn("Provisional at minute 465", progress["answer"])
        self.assertEqual(progress["asof"], "2031-01-02T18:45+00:00")
        daily = self.ask("Daily score 2031-01-02")
        self.assertIn("1 of 3 shifts closed. Score withheld", daily["answer"])

    def test_scope_and_coverage_remain_explicit(self):
        with self.assertRaises(ValueError):
            self.ask("Fleet plan busy vs cutoff late")
        forecast = self.ask("How much better?", "outlook:late")
        control = self.ask("How much better?", "economics:busy")
        self.assertNotEqual(forecast["plan_id"], control["plan_id"])
        for result, n in ((forecast, 27), (control, 28)):
            self.assertIn("Fleet total unknown", result["answer"])
            self.assertIn(f"same {n} priced aircraft", result["answer"].lower())

    def test_repeat_soi_and_unexcused_feedback(self):
        choose = self.ask("Revalidation CHECK-01")
        self.assertEqual(choose["section"], "inspections")
        for phrase in ("multiple lines", "0006", "0021"):
            self.assertIn(phrase, choose["answer"])
        specific = self.ask("Revalidation on line 0006 CHECK-01")
        self.assertEqual(specific["links"], ["A06"])
        self.assertIn("12 issued, 12 open, 18 reserved", specific["answer"])
        self.assertIn("Revalidation is not yet eligible", specific["answer"])
        reasons = self.ask("Missing predecessor")
        for phrase in (
            "Manufacturing engineering and Industrial engineering",
            "Fulfillment",
            "never reduce the target",
            "full SOI completion",
        ):
            self.assertIn(phrase, reasons["answer"])


class DisconnectedExercise(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.choices = exercise.load_cases()

    def cli(self, lines=None):
        with TemporaryDirectory() as tmp:
            args = [sys.executable, "-I", "-S", "-B", str(Path(exercise.__file__))]
            if lines is None:
                args += ["--export"]
            else:
                Path(tmp, "test.jsonl").write_text("\n".join(lines), encoding="utf-8")
                args += ["--score", "test.jsonl"]
            return subprocess.run(args, cwd=tmp, capture_output=True, text=True)

    def test_example_messages_and_content(self):
        text = (ROOT / "LLM_HANDOFF.md").read_text(encoding="utf-8")
        request, result = [
            json.loads(s) for s in re.findall(r"```json\n(.*?)\n```", text, re.S)
        ]
        self.assertIs(request["stream"], False)
        user = json.loads(request["messages"][-1]["content"])
        self.assertEqual(set(user), {"question", "selection"})
        self.assertEqual(user["selection"], "soi")
        self.assertEqual(result["case_id"], self.data["cases"][0]["case_id"])
        self.assertEqual(
            exercise.parse_intent(result["content"], self.choices), "job_blocker"
        )

    def test_prompts_omit_the_key_and_expected_label_from_messages(self):
        export = self.cli()
        self.assertEqual(export.returncode, 0, export.stderr)
        rows = list(map(json.loads, export.stdout.splitlines()))
        self.assertEqual(len(rows), 20)
        self.assertEqual(
            Counter(c["expected"] for c in self.data["cases"]),
            dict(job_blocker=5, part_timing=5, clarify=5, unsupported=5),
        )
        for case, row in zip(self.data["cases"], rows, strict=True):
            self.assertEqual(set(row), {"case_id", "messages"})
            self.assertEqual(row["case_id"], case["case_id"])
            system, user = row["messages"]
            self.assertEqual(system, {"role": "system", "content": self.data["system"]})
            self.assertEqual(user["role"], "user")
            self.assertEqual(
                json.loads(user["content"]),
                {k: case[k] for k in ("selection", "question")},
            )

    def test_invalid_responses_never_become_a_read(self):
        valid = '{"intent":"part_timing"}'
        parse = exercise.parse_intent
        self.assertEqual(parse(valid.ljust(256), self.choices), "part_timing")
        for bad in (
            None,
            1,
            [],
            '{"intent":["part_timing"]}',
            "{}",
            '{"intent":null}',
            valid.ljust(257),
            "\ud800",
            valid + valid,
            "Answer " + valid,
            "```json\n" + valid + "\n```",
            '{"intent":"part_timing","intent":"part_timing"}',
            '{"intent":"part_timing","line":"0029"}',
            '{"intent":"approve_task"}',
        ):
            with self.subTest(reply=repr(bad)):
                self.assertIsNone(parse(bad, self.choices))

    def test_scorer_with_fabricated_labels_and_missing_or_invalid_rows(self):
        # This verifies the harness. It measures no model.
        rows = [
            dict(case_id=c["case_id"], content=json.dumps({"intent": c["expected"]}))
            for c in self.data["cases"]
        ]
        good = self.cli(map(json.dumps, reversed(rows)))
        self.assertEqual(good.returncode, 0, good.stderr)
        self.assertEqual(
            json.loads(good.stdout), dict(cases=20, correct=20, counts={}, issues={})
        )
        rows[0]["content"] = None
        rows[1]["content"] = '{"intent":"job_blocker"}'
        rows[2]["content"] = "DO_NOT_ECHO"
        failed = self.cli(map(json.dumps, rows[:-1]))
        self.assertEqual(failed.returncode, 1)
        self.assertNotIn("DO_NOT_ECHO", failed.stdout + failed.stderr)
        self.assertEqual(
            json.loads(failed.stdout),
            dict(
                cases=20,
                correct=16,
                counts=dict(invalid=2, wrong_intent=1, missing=1),
                issues=dict(
                    Q01="invalid", Q02="wrong_intent", Q03="invalid", Q20="missing"
                ),
            ),
        )
        row = json.dumps(rows[0])
        for malformed in (
            [row, row],
            [row.replace("Q01", "DO_NOT_ECHO")],
            ['{"case_id":"Q01","case_id":"Q01","content":null}'],
            ["DO_NOT_ECHO"],
        ):
            invalid = self.cli(malformed)
            self.assertEqual(invalid.returncode, 2)
            self.assertEqual(invalid.stdout, "")
            self.assertNotIn("DO_NOT_ECHO", invalid.stderr)


if __name__ == "__main__":
    unittest.main()
