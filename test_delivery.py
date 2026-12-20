"""Reject incomplete application evidence. Fixture times here are artificial."""

import json
import unittest
from copy import deepcopy
from pathlib import Path

from audit_delivery import check, role_evidence
from workload import SCENES, digest, encode


EVIDENCE = Path(__file__).parent / "evidence"


class DeliveryAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = (EVIDENCE / "render-verified.json").read_bytes()
        rows = json.loads(cls.raw)["rows"]
        controls = {r["scene"]: r for r in rows if r["mode"] == "full"}
        dispatch = role_evidence()

        def fixture(width, start):
            return dict(
                width=width,
                role_s=start,
                dispatch=dispatch.copy(),
                boards=[
                    dict(
                        scene=scene,
                        rows=365,
                        elapsed_s=start + i,
                        cells=controls[scene]["rendered"]["cells"],
                    )
                    for i, scene in enumerate(SCENES, 1)
                ],
            )

        cls.fixture = dict(
            paths=21,
            report=digest(cls.raw),
            worst_ordinary_s=max(r["board_s"] for r in rows if r["ordinary"]),
            benchmark_done_s=600,
            desktop=fixture(1440, 610),
            phone=fixture(390, 640),
            complete_s=650,
            charged_s=651,
            within_900s=True,
        )

    def setUp(self):
        self.run_data = deepcopy(self.fixture)

    def test_link_to_benchmark(self):
        self.assertEqual(check(self.raw, self.run_data), 651)
        with self.assertRaisesRegex(ValueError, "Different benchmark"):
            check(self.raw + b" ", self.run_data)
        reduced = json.loads(self.raw)
        reduced["rows"].pop()
        raw = encode(reduced)
        self.run_data["report"] = digest(raw)
        with self.assertRaisesRegex(ValueError, "reference dimensions"):
            check(raw, self.run_data)

    def test_rendered_board(self):
        boards = self.run_data["phone"]["boards"]
        for k, wrong in (("cells", "0" * 64), ("rows", 364), ("scene", "quiet")):
            original = boards[-1].copy()
            boards[-1][k] = wrong
            with self.assertRaisesRegex(ValueError, "Wrong board"):
                check(self.raw, self.run_data)
            boards[-1] = original
        boards.pop()
        with self.assertRaisesRegex(ValueError, "Missing board"):
            check(self.raw, self.run_data)

    def test_exports_must_match_plan_even_if_both_layouts_agree(self):
        for k in ("desktop", "phone"):
            self.run_data[k]["dispatch"]["export"] = "e" * 64
        with self.assertRaisesRegex(ValueError, "dispatch export"):
            check(self.raw, self.run_data)

    def test_account_for_every_stage(self):
        for k, wrong in (
            ("benchmark_done_s", 1),
            ("complete_s", 635),
            ("charged_s", 901),
            ("charged_s", float("nan")),
            ("within_900s", False),
        ):
            with self.assertRaises(ValueError):
                check(self.raw, self.run_data | {k: wrong})
        self.run_data["phone"]["boards"][4]["elapsed_s"] = 601
        with self.assertRaisesRegex(ValueError, "out of order"):
            check(self.raw, self.run_data)

    def test_actual_delivery_and_previous_matching_trials(self):
        from audit_series import compare

        report = (EVIDENCE / "complete-run.json").read_bytes()
        receipt = json.loads((EVIDENCE / "complete-delivery.json").read_bytes())
        self.assertLessEqual(check(report, receipt), 900)
        orders = [json.loads(report)]
        for offset in (1, 2):
            orders.append(json.loads((EVIDENCE / f"render-{offset}.json").read_bytes()))
        self.assertTrue(compare(orders)["matched"])
