"""Job-level trace must explain overlapping constraints without double counting."""

from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace
from unittest import TestCase

from etrac import Operation
from fleet_cases import DUE
from fleet_follow import index
from forward_delivery import evidence
from forward_impact import affected, routes
from forward_projection import check, project
from forward_supply import Release
from model import Edge
from planner import solve
from test_forward_projection import INDEX, fitting, linked


def fixture(case, events, mapping=INDEX, holds=()):
    view = project(case, events, mapping, holds)
    result = check(view, solve(view.expected))
    assert result.complete
    ctx = index(
        view.physical,
        result.forecast,
        SimpleNamespace(assignments=[]),
        conditional=result.conditional,
    )
    return ctx, evidence(result)


class LinkedWork(TestCase):
    def test_cross_aircraft_overlap_reports_every_unresolved_input(self):
        c = linked()
        c = replace(
            c, rows=(c.rows[0], replace(c.rows[1], active_constraints=("check",)))
        )
        ctx, info = fixture(
            c,
            [
                fitting(DUE + 90),
                fitting(DUE + 30, token="other"),
                fitting(DUE + 100, token="late", key="next"),
            ],
            INDEX | {"next": Operation("0001", "next")},
            [Release("B", "check", DUE, DUE + 100)],
        )
        before = deepcopy(info)
        result = affected(ctx, info, "fitting")
        self.assertEqual(result["by_aircraft"], {"A": 2, "B": 1})
        self.assertEqual(result["waiting_on_part"], 3)
        first, second, last = result["items"]
        self.assertEqual(
            (first["via"], first["steps"], first["relation"]), (None, 0, "direct")
        )
        self.assertEqual(first["other_impacts"], ["other"])
        self.assertEqual((second["via"], second["steps"]), ("first", 1))
        self.assertEqual((last["via"], last["steps"]), ("next", 2))
        self.assertEqual(last["other_impacts"], ["late", "other"])
        self.assertEqual(last["holds"], ["B · check"])
        self.assertTrue(
            all(r["conditional"] and not r["committed"] for r in result["items"])
        )
        self.assertEqual(affected(ctx, info, "late")["total"], 2)
        # A different team owns the direct and intermediate jobs. The
        # selected descendant still inherits the entire dependency chain.
        group = affected(ctx, info, "fitting", selected={last["key"]})
        self.assertEqual(group["items"], [last])
        self.assertEqual(group["total"], 1)
        self.assertEqual(group["by_aircraft"], {"B": 1})
        self.assertEqual(group["first"], last["start"])
        self.assertEqual(group["last"], last["end"])
        self.assertIsNone(affected(ctx, info, "fitting", selected=set()))
        self.assertEqual(before, info)

    def test_shared_child_and_mandatory_pair_cycles_count_once(self):
        c = linked()
        c = replace(
            c,
            jobs=c.jobs
            | {"B": replace(c.jobs["B"], parents=(Edge("next"), Edge("first")))},
        )
        ctx, info = fixture(c, [fitting(DUE + 90)])
        result = affected(ctx, info, "fitting")
        self.assertEqual(result["total"], 3)
        self.assertEqual(result["items"][-1]["via"], "first")
        fake = SimpleNamespace(
            case=SimpleNamespace(required_pairs=(("task", "observer"),)),
            children={
                "task": [("observer", Edge("task", "SAME")), ("child", Edge("task"))]
            },
        )
        reached = routes(fake, "observer")
        self.assertEqual(reached["task"], (1, "observer", "paired"))
        self.assertEqual(reached["child"], (2, "task", "FS"))
        self.assertEqual(len(reached), 3)

    def test_an_arrived_impact_cannot_be_credited_for_clearing_another_one(self):
        ctx, info = fixture(
            linked(),
            [
                fitting(DUE + 90, actual_arrival="2031-01-01"),
                fitting(DUE + 90, token="other"),
            ],
        )
        result = affected(ctx, info, "fitting")
        self.assertFalse(result["active"])
        self.assertEqual((result["waiting_on_part"], result["conditional"]), (0, 3))
        self.assertEqual(result["items"][-1]["other_impacts"], ["other"])
        self.assertEqual(affected(ctx, info, "other")["waiting_on_part"], 3)

    def test_offset_and_source_checks(self):
        ctx, info = fixture(linked(), [fitting(DUE + 90)])
        self.assertEqual(
            [x["key"] for x in affected(ctx, info, "fitting", "1")["items"]],
            ["next", "B"],
        )
        self.assertEqual(affected(ctx, info, "fitting", 3)["items"], [])
        for bad in (False, -1, "-10", "1.0", 0.1, 10**9):
            with self.subTest(value=bad), self.assertRaises(ValueError):
                affected(ctx, info, "fitting", bad)
        with self.assertRaises(ValueError):
            affected(ctx, info, "other")
        for key, value in (
            ("successors", 0),
            ("restricted", False),
            ("scheduled", None),
            ("contingent", 0),
        ):
            wrong = deepcopy(info)
            wrong["parts"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                affected(ctx, wrong, "fitting")
