"""No inferred shift credit or savings in read-only agent explanations."""

import unittest
from unittest.mock import patch

from fleet_explain import query, explain_method
from fleet_release import get


class ClosedAndPossible(unittest.TestCase):
    def test_results_do_not_use_a_future_close(self):
        before = query("Fleet replay initial closed results", "")
        self.assertIn("no closed shifts", before["answer"])
        partial = query("Fleet replay busy daily score 2031-01-02", "")
        self.assertIn("1 of 3 shifts closed", partial["answer"])
        self.assertIn("Score withheld", partial["answer"])
        self.assertNotIn("of 100", partial["answer"])
        last = query("Closed results", "economics:busy")
        self.assertIn("2031-01-02 shift 3", last["answer"])
        self.assertEqual(last["asof"], partial["asof"])
        self.assertEqual(last["plan_id"], partial["plan_id"])
        self.assertEqual(last["revision"], partial["revision"])

    def test_score_includes_shift_day_and_unit(self):
        args = dict(scene="recovery", period="day", date="2031-01-02")
        for end, options in [
            ("", {}),
            (" shift 3", dict(duty="3")),
            (" for Team work", dict(level="team", unit="work")),
            (" for Position 1", dict(level="superintendent", unit="Position 1")),
            (" for MBU Inspection", dict(level="mbu", unit="Inspection")),
        ]:
            with self.subTest(end=end):
                d = get("economics/performance", args | options)["results"]
                resp = query("Fleet replay recovery performance 2031-01-02" + end, "")
                text = resp["answer"]
                self.assertIn(f"Score {d['score']:.1f} of 100", text)
                self.assertIn(
                    f"{d['summary']['P']:,} of {d['summary']['B']:,} planned", text
                )
        text = query(
            "Performance 2031-01-02 through 2031-01-03 shift 3", "economics:recovery"
        )
        self.assertIn("2 of 2 shifts closed", text["answer"])

    def test_no_broad_default_when_a_filter_is_unsupported(self):
        for q in (
            "Team other performance",
            "daily score",
            "performance 2031-01-02 shift 4",
            "performance 2031-01-02 to",
            "performance for position 7",
        ):
            answer = query(q, "economics:recovery")["answer"]
            self.assertNotIn("of 100", answer)
            self.assertIn("Choose one closed period", answer)

    def test_method_answer_requires_the_matching_release(self):
        from fleet_study_view import results
        from forward_release import get as read_outlook

        for name, timeline, read in (
            ("outlook", "outlook", read_outlook),
            ("economics", "control", get),
        ):
            study = results(timeline=timeline)
            shift = read(name, {"scene": "late"})
            method = next(m for m in study["methods"] if m["method"] == shift["method"])
            answer = query("Why this method?", name + ":late")
            self.assertEqual(answer["study_revision"], study["revision"])
            self.assertEqual(answer["plan_id"], shift["plan_id"])
            self.assertIn(method["name"], answer["answer"])
            self.assertIn(method["approach"], answer["answer"])
            self.assertIn(study["selection_reason"], answer["answer"])
            self.assertIn(f"{method['full']['cases']} fully priced", answer["answer"])
            self.assertIn(f"{method['partial']['cases']} partial", answer["answer"])
            self.assertIn("Optimality is unproved", answer["answer"])
            with patch("fleet_study_view.results", return_value=study):
                for k in ("plan_id", "revision", "method", "availability_revision"):
                    with (
                        self.subTest(timeline=timeline, key=k),
                        self.assertRaises(ValueError),
                    ):
                        explain_method(shift | {k: "unrelated"}, "late", timeline)

    def test_proof_is_for_exact_selected_schedule(self):
        data = get("economics/study", {"cohort": "heldout"})
        for record in data["cases"]:
            response = query("How much better?", "economics:" + record["scene"])
            self.assertEqual(response["plan_id"], record["plan_id"])
            self.assertEqual(response["revision"], record["revision"])
            q = record["quality"]
            answer = response["answer"]
            self.assertIn(f"at most {q['remaining']:,} units", answer)
            self.assertIn(f"lower bound {q['lower']:,} units", answer)
            if q["full"]:
                self.assertIn(f"{q['captured_bp'] / 100:.2f}%", answer)
            else:
                self.assertIn("Fleet total unknown", answer)
                self.assertNotIn("%", answer)
                self.assertIn(f"{record['priced']} priced aircraft", answer)
