"""Exercise the fifth method, including its independent displacement audit."""

from copy import deepcopy
from dataclasses import asdict, replace
from importlib.util import find_spec
import unittest
from unittest.mock import patch

from benchmark import changes, lead
from fleet_cases import interlocked, reversal, six_aircraft
from fleet_closeout_audit import movements, receipt
from fleet_cost import compare
from fleet_dispatch import SearchLimit
from fleet_neighborhood import Model, improve
from fleet_oracle import exact
from fleet_search import SearchPolicy, optimize
from planner import decode
from verify import verify


def record(c, old, p):
    d = compare(old, p.plan)
    return dict(
        method="closeout",
        trials=[asdict(t) for t in p.trials],
        protected=len([b for b in lead(c, old) if b in c.locks]),
        next_shift=len(lead(c, p.plan)),
        status=p.status,
        selected=p.selected,
        known_priced=tuple(
            sorted(a for a, t in p.plan.penalties.items() if t is not None)
        ),
        subtotal=sum(k for k in p.plan.penalties.values() if k is not None),
        penalty=p.plan.total,
        comparison=d,
    )


class CloseoutTests(unittest.TestCase):
    def test_common_policy_and_failures(self):
        for k, v in (
            ("cells", -1),
            ("width", 0),
            ("group", True),
            ("after", -1),
            ("after", 65),
            ("radius", 0),
            ("nodes", 0),
            ("seconds", 1e9),
            ("seconds", float("nan")),
        ):
            with self.subTest(k=k, v=v), self.assertRaises(ValueError):
                SearchPolicy(**{"close_" + k: v})
        c = reversal()
        policy = SearchPolicy(exact_jobs=0)
        starting = optimize(c, "capacity", policy=policy)
        for error in (SearchLimit, ImportError("no local solver", name="scipy")):
            seen = []
            with patch("fleet_search.improve", side_effect=error):
                p = optimize(
                    c,
                    "closeout",
                    policy=policy,
                    on_verified=lambda _, b: seen.append(b),
                )
            self.assertEqual(p.status, "LIMIT")
            self.assertEqual(p.plan, starting.plan)
            self.assertEqual(p.plan, seen[-1])
            self.assertIn(
                p.trials[-1].decision, ("solver unavailable", "search cutoff")
            )
            self.assertTrue(all(verify(c, t) for t in seen))
        with patch.object(Model, "solve") as unused:
            p = optimize(c, "closeout", policy=policy)
            unused.assert_not_called()
        detail = p.trials[-1].details["slices"][0]
        self.assertGreater(detail["profiles"], 0)
        self.assertEqual(detail["excluded"], detail["profiles"])
        self.assertEqual(p.plan, starting.plan)
        from experiments.turns import draw

        c = draw(711)
        starting = optimize(c, "capacity", policy=policy)
        with patch.object(Model, "solve", return_value=(None, 100)) as limited:
            p = optimize(c, "closeout", policy=policy)
            limited.assert_called_once()
        self.assertEqual(p.status, "LIMIT")
        self.assertEqual(p.plan, starting.plan)
        self.assertEqual(p.trials[-1].details["slices"][-1]["status"], "LIMIT")
        self.assertEqual(p.selected, starting.selected)
        self.assertIsNone(p.trials[-1].delta)
        receipt(record(c, starting.plan, p), asdict(policy))

    def test_solver_failure_cannot_claim_credit_or_erase_the_schedule(self):
        from experiments.turns import draw
        from fleet_neighborhood import Outside, Neighborhood

        c = draw(711)
        policy = SearchPolicy(exact_jobs=0)
        incumbent = optimize(c, "capacity", policy=policy)
        for target, exc, status in (
            (
                patch.object(
                    Model, "solve", side_effect=RuntimeError("solver offline")
                ),
                RuntimeError,
                "FAILED",
            ),
            (
                patch.object(
                    Model, "solve", side_effect=ValueError("bad integer result")
                ),
                ValueError,
                "FAILED",
            ),
            (
                patch.object(
                    Neighborhood, "positions", side_effect=Outside("credential limit")
                ),
                Outside,
                "UNSUPPORTED",
            ),
        ):
            with self.subTest(error=exc.__name__), target as failing:
                seen = []
                result = optimize(
                    c,
                    "closeout",
                    policy=policy,
                    on_verified=lambda k, p: seen.append((k, p)),
                )
                failing.assert_called_once()
                self.assertEqual(result.plan, incumbent.plan)
                self.assertEqual((result.selected, result.plan), seen[-1])
                self.assertEqual(result.status, status)
                self.assertTrue(verify(c, result.plan))
                self.assertIsNone(result.trials[-1].delta)
                self.assertEqual(
                    result.trials[-1].decision,
                    "solver failure"
                    if status == "FAILED"
                    else "unsupported neighborhood",
                )
                with self.assertRaises(ValueError):
                    receipt(record(c, incumbent.plan, result), asdict(policy))

    def test_fault_falls_back_through_verification_and_local_publication(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from benchmark import restore
        from experiments.turns import draw
        from fleet_crew import Evidence
        from fleet_cycle import run_cycle
        from fleet_intake import Input
        from shift_cycle import Cut, Completion, compare as close, restore as thaw
        from verify import verify_board

        # The oracle's abstract minute zero is midnight UTC. This site is
        # at 22:00, with exactly the same physical liability anchor.
        c = draw(711)
        c = replace(
            c,
            zone="Etc/GMT+2",
            rules={
                a: replace(v, clock=replace(v.clock, day_offset=0, minute_of_day=1320))
                for a, v in c.rules.items()
            },
        )
        case = Input(
            c,
            Evidence(c.cutoff, ()),
            dict(fallback=False, normalized="a" * 64, assumptions="b" * 64),
        )
        reference = optimize(c, "capacity").plan
        devices = []

        def readback(path, device):
            # A serialization unit test. Browser readiness is measured separately.
            devices.append(device)
            return verify_board(c, reference, path.read_bytes(), three_shift=True)

        with (
            TemporaryDirectory() as root,
            patch("fleet_cycle.read", return_value=case),
            patch.object(
                Model, "solve", side_effect=RuntimeError("synthetic solver fault")
            ) as unused,
        ):
            path = Path(root) / "output"
            report, _, plan, _ = run_cycle(
                None, path, None, "quiet", "closeout", "full", "", None, readback
            )
            unused.assert_called_once()
            self.assertEqual(devices, ["desktop", "phone"])
            self.assertEqual(report["status"], "FAILED")
            self.assertEqual(report["trials"][-1]["decision"], "solver failure")
            self.assertEqual(
                report["trials"][-1]["details"]["error"], "synthetic solver fault"
            )
            self.assertTrue(verify(c, plan))
            self.assertEqual(plan.work, reference.work)
            self.assertEqual(
                restore((path / "forecast.json").read_bytes()).work, reference.work
            )
            frozen = thaw((path / "dispatch.json").read_bytes())
            self.assertEqual(frozen.id, report["plan_id"])
            self.assertEqual(report["credit"]["shift_number"], 3)
            self.assertEqual(
                frozen.source.done,
                (Completion("earlier", None, c.cutoff - 15, c.cutoff),),
            )
            key = frozen.assignments[0].job
            at = frozen.until
            observed = Cut(
                at,
                (),
                (Completion(key, None, at, at), Completion("outside", None, at, at)),
            )
            closed = close(frozen, observed)
            self.assertEqual(closed["earned"], 0)
            self.assertIsNone(closed["score"])
            self.assertEqual(closed["unplanned"], [])
            self.assertEqual(closed["unresolved"], len(frozen.assignments))

    def test_invalid_plan_cannot_replace_incumbent(self):
        c = reversal()
        policy = SearchPolicy(exact_jobs=0)
        start = optimize(c, "capacity", policy=policy).plan
        invalid = replace(start, work=start.work[:-1])
        from fleet_neighborhood import Result

        with patch(
            "fleet_search.improve", return_value=Result(invalid, (), "COMPLETE", 1)
        ):
            p = optimize(c, "closeout", policy=policy)
        self.assertEqual(p.plan, start)
        self.assertTrue(verify(c, p.plan))
        self.assertEqual(p.trials[-1].decision, "verification failed")
        with self.assertRaises(ValueError):
            receipt(record(c, start, p), asdict(policy))


@unittest.skipUnless(find_spec("scipy"), "The fifth method needs local SciPy")
class CloseoutAuditTests(unittest.TestCase):
    def test_no_shortcuts_before_or_after_closeout(self):
        policy = SearchPolicy(exact_jobs=0)
        for c in (
            six_aircraft(),
            reversal(),
            reversal(True),
            interlocked(),
            interlocked(blocked=True),
        ):
            start = optimize(c, "capacity", policy=policy)
            answer = optimize(c, "closeout", policy=policy)
            self.assertEqual(answer.status, "VERIFIED")
            self.assertEqual(
                [replace(t, seconds=0) for t in start.trials],
                [replace(t, seconds=0) for t in answer.trials[:-1]],
            )
            self.assertTrue(verify(c, answer.plan))
            row = record(c, start.plan, answer)
            receipt(row, asdict(policy))
            movements(c, start.plan, answer.plan, row, asdict(policy))
            self.assertEqual(row["comparison"].covered_change, 0)
            self.assertEqual(row["penalty"], exact(c).lower_bound)
            self.assertEqual(answer.label, "best verified plan found")

    def test_signed_savings_and_assignment_lineage(self):
        c = six_aircraft()
        base = decode(c, "ABCDEF")
        result = improve(c, base, width=6, group=6, radius=5)
        p = result.plan
        old = {b.key: b for b in base.work}
        moved = sum(old[b.key].start != b.start for b in p.work)
        row = dict(
            status="VERIFIED",
            method="closeout",
            selected="closeout",
            trials=[
                dict(
                    name="baseline",
                    decision="incumbent",
                    subtotal=base.total,
                    blocked=len(base.blocked),
                ),
                dict(
                    name="closeout",
                    blocked=len(p.blocked),
                    decision="accepted",
                    covered=sorted(base.penalties),
                    subtotal=p.total,
                    total=p.total,
                    delta=asdict(compare(base, p)),
                    seconds=result.seconds + 0.001,
                    details=dict(
                        status=result.status,
                        compact=True,
                        slices=[asdict(s) for s in result.slices],
                        moved=moved,
                        same_time_reassigned=sum(
                            old[b.key] != b and old[b.key].start == b.start
                            for b in p.work
                        ),
                        dispatch=changes(lead(c, base), lead(c, p)),
                    ),
                ),
            ],
            known_priced=sorted(base.penalties),
            subtotal=p.total,
            penalty=p.total,
            protected=0,
            next_shift=len(lead(c, p)),
        )
        policy = asdict(SearchPolicy(close_group=6, close_width=6, close_radius=5))
        receipt(row, policy)
        movements(c, base, p, row, policy)
        for name, value in (
            ("seconds", 1e7),
            ("lo", 1),
            ("status", "OPTIMAL"),
            ("nodes", 5001),
            ("changed", 7),
            ("improvement", 0),
            ("hi", 12),
        ):
            changed = deepcopy(row)
            changed["trials"][-1]["details"]["slices"][0][name] = value
            with self.subTest(name=name), self.assertRaises(ValueError):
                receipt(changed, policy)
                movements(c, base, p, changed, policy)
        with self.assertRaises(ValueError):
            movements(c, base, base, row, policy)
        with self.assertRaises(ValueError):
            movements(replace(c, locks=(base.work[0],)), base, p, row, policy)
