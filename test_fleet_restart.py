"""Second starting order must beat the entire verified first path."""

from copy import deepcopy
from dataclasses import asdict, replace
from importlib.util import find_spec
import json
import unittest
from unittest.mock import patch

from audit_fleet import search_path
from experiments.turns import draw
from fleet_cases import six_aircraft
from fleet_closeout_audit import receipt, restart_path
from fleet_dispatch import SearchLimit
from fleet_neighborhood import improve
from fleet_search import SearchPolicy, optimize
from test_fleet_closeout import record
from verify import verify

POLICY = SearchPolicy(close_cells=0, exact_jobs=0, close_width=6)


def solve(c, policy):
    capacity, first, second = (
        optimize(c, m, policy=policy) for m in ("capacity", "closeout", "restart")
    )
    prefix = record(c, capacity.plan, first)
    row = record(c, first.plan, second) | dict(method="restart")
    if search_path(row)[:-1] != search_path(prefix):
        raise AssertionError("changed incumbent")
    row.pop("comparison")
    return capacity.plan, first.plan, second.plan, json.loads(json.dumps(row))


def validate(c, policy, a, b, p, row):
    receipt(row, asdict(policy))
    restart_path(c, a, b, p, row, asdict(policy))


@unittest.skipUnless(find_spec("scipy"), "Restricted solves require local SciPy")
class RestartTests(unittest.TestCase):
    def test_losing_initial_order_can_win_on_fully_priced_forecasts(self):
        for seed, decision, total in (
            (711, "more expensive", 23242),
            (713, "accepted", 18880),
            (715, "accepted", 22540),
            (717, "tie", 21988),
            (712, "more expensive", None),
            (716, "more expensive", None),
        ):
            with self.subTest(seed=seed):
                c = draw(seed)
                a, b, p, row = solve(c, POLICY)
                validate(c, POLICY, a, b, p, row)
                trial = row["trials"][-1]
                self.assertEqual(trial["decision"], decision)
                self.assertEqual(p.total, total)
                self.assertTrue(verify(c, p))
                if decision == "accepted":
                    source = next(
                        t for t in row["trials"] if t["name"] == "capacity-0-roster"
                    )
                    self.assertGreater(source["total"], a.total)
                    self.assertLess(p.total, b.total)
                    self.assertEqual(row["selected"], "restart")
                else:
                    self.assertEqual(b, p)
                if total is None:
                    self.assertIsNone(trial["delta"]["total_change"])

    def test_no_double_credit_for_duplicate_or_partial_restart(self):
        c = six_aircraft()
        a, b, p, row = solve(c, POLICY)
        validate(c, POLICY, a, b, p, row)
        self.assertEqual(row["trials"][-1]["decision"], "duplicate")
        self.assertEqual(p, b)
        self.assertEqual(p.total, 2925)
        row["trials"][-1]["subtotal"] = 0
        with self.assertRaises(ValueError):
            validate(c, POLICY, a, b, p, row)
        c = draw(716)
        policy = replace(POLICY, close_passes=1)
        a, b, p, row = solve(c, policy)
        validate(c, policy, a, b, p, row)
        self.assertIsNone(p.total)
        self.assertEqual(row["selected"], "restart")
        row["trials"][-1]["delta"]["total_change"] = -1
        with self.assertRaises(ValueError):
            validate(c, policy, a, b, p, row)

    def test_discarded_proposals_are_verifiable_and_never_published(self):
        c = draw(711)
        policy = replace(POLICY, close_passes=1)
        a, b, p, row = solve(c, policy)
        validate(c, policy, a, b, p, row)
        self.assertEqual(p, b)
        self.assertNotEqual(a, p)
        self.assertEqual(row["trials"][-1]["decision"], "more expensive")
        with self.assertRaises(ValueError):
            validate(c, policy, a, b, a, row)
        for fault in (
            "order",
            "origin",
            "digest",
            "price",
            "restore",
            "drop",
            "time",
            "credit",
            "crew",
            "repeat",
            "omit",
            "total",
            "incomplete",
            "dispatch",
            "missing",
            "incipient",
        ):
            changed = deepcopy(row)
            t = changed["trials"][-1]
            details = t["details"]
            edits = details["last_edits"]
            if fault == "order":
                source = next(
                    x for x in changed["trials"] if x["name"] == "capacity-0-roster"
                )
                source["details"]["order"].reverse()
            elif fault == "origin":
                details["starting"] = "baseline"
            elif fault == "digest":
                details["source_id"] = "0" * 64
            elif fault == "price":
                t["subtotal"] += 1
            elif fault == "restore":
                changed["selected"] = "restart"
            elif fault == "drop":
                del details["last_edits"]
            elif fault == "time":
                edits[0][1] += 15
            elif fault == "credit":
                t["decision"] = "accepted"
            elif fault == "crew":
                edits[0][2] = "outside"
            elif fault == "repeat":
                edits[1] = edits[0]
            elif fault == "omit":
                edits.pop()
            elif fault == "total":
                t["total"] = None
            elif fault == "incomplete":
                details["status"] = "LIMIT"
            elif fault == "dispatch":
                details["dispatch"]["kept"] += 1
            elif fault == "missing":
                changed["trials"].pop()
            else:
                changed["trials"] = changed["trials"][-2:]
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                validate(c, policy, a, b, p, changed)

    def test_timeout_or_corruption_preserves_first_verified_winner(self):
        c = draw(711)
        first = optimize(c, "closeout", policy=POLICY)
        for fault, status in (
            ("limit", "LIMIT"),
            ("failure", "FAILED"),
            ("invalid", "FAILED"),
        ):
            calls = []
            seen = []

            def disrupted(case, base, **kwargs):
                calls.append(1)
                if len(calls) == 4:
                    if fault == "limit":
                        raise SearchLimit
                    if fault == "failure":
                        raise RuntimeError("synthetic second start")
                    valid = improve(case, base, **kwargs)
                    return replace(
                        valid, plan=replace(valid.plan, work=valid.plan.work[1:])
                    )
                return improve(case, base, **kwargs)

            with (
                self.subTest(fault=fault),
                patch("fleet_search.improve", side_effect=disrupted),
            ):
                answer = optimize(
                    c,
                    "restart",
                    policy=POLICY,
                    on_verified=lambda n, q: seen.append((n, q)),
                )
                self.assertEqual(answer.status, status)
                self.assertEqual(answer.plan, first.plan)
                self.assertEqual(seen[-1], ("closeout", first.plan))
                self.assertTrue(verify(c, answer.plan))
                self.assertIsNone(answer.trials[-1].delta)
                self.assertEqual(len(calls), 4)
                row = record(c, first.plan, answer) | dict(method="restart")
                if status == "LIMIT":
                    receipt(row, asdict(POLICY))
                else:
                    with self.assertRaises(ValueError):
                        receipt(row, asdict(POLICY))

    def test_compact_last_witness_reconciles_tied_plans(self):
        c = draw(715)
        policy = SearchPolicy(exact_jobs=0)
        a, b, p, row = solve(c, policy)
        validate(c, policy, a, b, p, row)
        self.assertEqual(p, b)
        trial = row["trials"][-1]
        self.assertEqual(trial["decision"], "tie")
        self.assertGreater(len(trial["details"]["last_edits"]), 0)
        self.assertEqual(p.total, 22031)
