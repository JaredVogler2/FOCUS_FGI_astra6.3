"""The deterministic guide must use the same cutoff, scope and scenario study."""

from unittest import TestCase

from decision_data import DIGESTS
from fleet_explain import query
from forward_release import get


class Evidence(TestCase):
    def test_generic_questions_do_not_switch_timelines(self):
        for q in ("What needs intervention?", "Cost of delay", "Forecast risk"):
            self.assertIsNone(query(q, ""))
            self.assertIsNone(query(q, "WO-4101"))
            self.assertEqual(query(q, "outlook:busy")["section"], "command")

    def test_asof_and_zero_are_distinct_from_unknown(self):
        for at, expected in (
            (0, "0 act now"),
            (360, "5 act now"),
            (465, "1 act now"),
            (480, "382 open handoffs"),
        ):
            r = query(f"Interventions at minute {at}", "outlook:busy")
            self.assertEqual(r["section"], "command")
            self.assertEqual(r["decision_revision"], DIGESTS["busy"])
            self.assertEqual(
                r["asof"],
                get("outlook/tracker", dict(scene="busy", elapsed=str(at)))["asof"],
            )
            self.assertIn(expected, r["answer"])
        for request in ("interventions minute 481", "interventions minute 1 minute 3"):
            with self.assertRaises(ValueError):
                query(request, "outlook:busy")
        with self.assertRaises(ValueError):
            query("interventions at close", "outlook:recovery")

    def test_job_and_risk_answers_follow_authority(self):
        for question, expected in [
            ("Fleet plan busy job impact SIM-LONG", "+81,600 fleet units"),
            ("Fleet plan busy job impact A29-0141", "+81,600 fleet units"),
            ("Fleet plan busy forecast confidence A29", "32% of scenario weight"),
            ("Fleet plan busy job impact A09-9999", "untested effect is unknown"),
            ("Fleet plan late forecast risk", "P90 unknown"),
            ("Fleet plan late job impact A13-0141", "Fleet change is unknown"),
            ("Command center", "4.8 of 100"),
        ]:
            with self.subTest(question=question):
                r = query(question, "")
                self.assertIn(expected, r["answer"])
                self.assertEqual(r["source"], "outlook")
                self.assertEqual(
                    DIGESTS[r["context"].split(":")[1]], r["decision_revision"]
                )
        self.assertNotEqual(
            query("Forecast risk", "economics:busy").get("section"), "command"
        )
