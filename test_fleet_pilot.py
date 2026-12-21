"""Preserve the 9,000-job pilot and exact four-arm control identities."""

from copy import deepcopy
import json
from pathlib import Path
import unittest

from audit_fleet import audit
from fleet_evaluation import closeout_summary, restart_summary

HOME = Path(__file__).parent / "evidence"


class PilotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads((HOME / "fleet-window-smoke.json").read_bytes())

    def test_complete_ordinary_delivery_and_identical_prior_cases(self):
        audit(self.doc)
        prior = json.loads((HOME / "fleet-capacity-smoke.json").read_bytes())
        rows = {(r["scene"], r["method"]): r for r in self.doc["rows"]}
        self.assertEqual(len(rows), 42)
        self.assertEqual(self.doc["source"], prior["source"])
        self.assertEqual(self.doc["suite"], "development")
        self.assertEqual(self.doc["size"], 9000)
        self.assertEqual({x["status"] for x in rows.values()}, {"VERIFIED"})
        self.assertEqual(sum(x["ordinary"] for x in rows.values()), 30)
        self.assertEqual(len(prior["rows"]), 28)
        for before in prior["rows"]:
            now = rows[before["scene"], before["method"]]
            for key in (
                "inputs",
                "schedule",
                "selected",
                "penalty",
                "prices",
                "finishes",
                "plan_id",
                "blocked_keys",
                "board",
                "cells",
                "forecast",
                "crew_id",
                "closure",
                "churn",
            ):
                self.assertEqual(
                    now[key], before[key], (before["scene"], before["method"], key)
                )
        self.assertEqual(
            closeout_summary([self.doc])["decisions"], {"accepted": 4, "tie": 3}
        )
        extra = restart_summary([self.doc])
        self.assertEqual(extra["decisions"], {"more expensive": 7})
        for t in extra["pairs"]:
            self.assertGreater(t["proposed_difference"], 0)
            self.assertEqual(t["accepted_difference"], 0)

    def test_a_losing_path_cannot_erase_its_first_closeout_or_be_relabelled(self):
        for change in [
            "bill",
            "prefix",
            "mutate",
            "drop",
            "count",
            "winner",
            "fake-duplicate",
        ]:
            d = deepcopy(self.doc)
            row = next(
                x
                for x in d["rows"]
                if x["scene"] == "removal" and x["method"] == "restart"
            )
            t = row["trials"][-1]
            if change == "bill":
                t["delta"]["covered_change"] -= 1
            if change == "prefix":
                row["trials"][-2]["details"]["slices"][0]["nodes"] += 1
            if change == "mutate":
                t["decision"] = "accepted"
            if change == "drop":
                row["trials"].pop()
            if change == "count":
                t["details"]["revisits"] += 1
            if change == "winner":
                row["selected"] = "restart"
            if change == "fake-duplicate":
                t["decision"] = "duplicate"
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit(d)
