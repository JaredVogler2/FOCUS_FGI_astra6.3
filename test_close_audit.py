"""The benchmark closeout audit must reject a plausible but altered delta."""

import json
import unittest
from copy import deepcopy
from pathlib import Path

from audit_closures import check
from reference_view import ReferenceView
from shift_cycle import Assignment, Completion, Cut, Frozen, compare
from workload import SCENES, digest


class AuditTest(unittest.TestCase):
    def test_closed_reference_summary(self):
        view = ReferenceView()
        for scene in ("initial", "busy", "bad"):
            with self.assertRaises(ValueError):
                view.closure(scene)
        rows = json.loads(
            (Path(__file__).parent / "evidence" / "closures.json").read_bytes()
        )
        self.assertEqual([r["scene"] for r in rows], list(SCENES[1:]))
        for i, row in enumerate(rows):
            receipt = next(
                r
                for r in view.report["rows"]
                if r["mode"] == "full" and r["scene"] == SCENES[i]
            )
            self.assertEqual(row["board"], receipt["board"])
            self.assertEqual(row["protected_earned"], 8)
            self.assertEqual(row["unresolved"], 0)
            self.assertEqual(row["planned"], 425)
            if i:
                self.assertEqual(rows[i - 1]["next_plan_id"], row["plan_id"])
        self.assertEqual((rows[1]["earned"], rows[1]["other_completions"]), (24, 448))

    def test_mismatched_evidence(self):
        k = "A01-0000"
        opening = Cut(0, ((k, "A01"),))
        plan = Frozen(
            opening,
            720,
            (Assignment(k, "A01", "work", ("P001",), 15, 105, True),),
            "sample",
        )
        close = Cut(720, (), (Completion(k, "A01", 105, 720),))
        board = b"<table><tbody><tr><td>1970-01-01 00:15</td><td>1970-01-01 01:45</td><td>A01</td><td>A01-0000</td><td>Baseline</td><td>P001 (work)</td><td></td><td></td><td>Yes</td></tr></tbody></table>"
        receipt = dict(protected=1, next_shift=1, board=digest(board))
        report = compare(plan, close) | dict(
            scene="quiet",
            previous_scene="initial",
            board=receipt["board"],
            next_plan_id="sample",
            protected_earned=1,
        )

        def audit(r, b=board):
            return check(
                r, (0, {k: ("A01", None)}), (720, {k: ("A01", 105)}), receipt, b
            )

        self.assertEqual(audit(report)["score"], 100)
        for changes in (
            dict(crew=["P002"]),
            dict(protected=False),
            dict(finished=None),
            dict(minutes=30),
            dict(state="Still open"),
            dict(soi="A01-0010"),
        ):
            bad = deepcopy(report)
            bad["outcomes"][0].update(changes)
            with self.assertRaises(ValueError):
                audit(bad)
        with self.assertRaises(ValueError):
            audit(report | dict(score=80))
        with self.assertRaises(ValueError):
            audit(report, board.replace(b"P001", b"P002"))
