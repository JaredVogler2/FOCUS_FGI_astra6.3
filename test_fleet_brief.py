"""Guard against stale extracts in the main scheduling decision."""

from copy import deepcopy
import json
from pathlib import Path
import unittest

from fleet_brief import brief, gap, NAMES
from fleet_study_view import study


class HeadlineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.history = Path(__file__).parent / "evidence" / "first-study"

        def read(key):
            return json.loads((cls.history / f"fleet-{key}.json").read_bytes())

        cls.docs = [read(s) for s in ("development", "heldout", "stress")]
        cls.verdict = read("decision")
        cls.results = read("evaluation")
        cls.prices = read("prices-development")

    def test_first_study_is_still_distinct(self):
        text = brief(self.docs, self.verdict, self.results, self.history)
        for match in (
            "7,112,707.47",
            "29.70%",
            "7.90%",
            "60 of 60",
            "57.87 s",
            "6,753",
            "84.2%",
            "64.4%",
        ):
            self.assertIn(match, text)
        self.assertNotIn("Capacity search", text)

    def test_reject_stale_certificate_or_artifact(self):
        args = (
            self.docs[0],
            self.verdict["reports"]["development"],
            self.verdict["selected"],
        )
        for field, value in (
            ("forecast", "0" * 64),
            ("upper_bp", -1),
            ("covered_bound", 1),
            ("priced", []),
        ):
            bad = deepcopy(self.prices)
            bad["items"][0][field] = value
            with (
                self.subTest(field=field),
                self.assertRaisesRegex(ValueError, "Unmatched"),
            ):
                gap(*args, bad)
        wrong = deepcopy(self.results)
        wrong["delivery_summary"]["max_ordinary_s"] = 1
        with self.assertRaisesRegex(ValueError, "readiness"):
            brief(self.docs, self.verdict, wrong, self.history)

    def test_forward_readme_reproduces(self):
        from fleet_brief import outlook_brief

        summary = outlook_brief()
        readme = Path(__file__).with_name("README.md").read_text(encoding="utf-8")
        self.assertIn(
            "<!-- ecd-brief -->\n" + summary + "\n<!-- end-ecd-brief -->", readme
        )

    def test_current_readme_reproduces(self):
        docs, verdict, evaluation = study()
        self.assertEqual(set(verdict["table"]), set(NAMES))
        self.assertIn(
            brief(docs, verdict, evaluation),
            Path(__file__).with_name("README.md").read_text(),
        )
