"""Match each published visit with the frozen assignment and source evidence."""

from dataclasses import replace
import unittest
from unittest.mock import patch

from fleet_follow import context
from fleet_inspection import balances, lookahead, visits
from fleet_release import ArtifactError, get, replay
from fleet_source import SCENES
from forward_release import replay as outlook
from etrac import stamp


class VisitTests(unittest.TestCase):
    def reconcile(self, model, timeline):
        expected = {
            "initial": (0, 30, 0, False, False, "forecast", "forecast"),
            "quiet": (0, 30, 0, False, False, "recorded", "forecast"),
            "busy": (12, 18, 12, False, False, "recorded", "forecast"),
            "late": (12, 18, 7, False, False, "recorded", "forecast"),
            "removal": (12, 0, 7, True, False, "recorded", "forecast"),
            "fallback": (12, 0, 0, True, True, "recorded", "forecast"),
            "recovery": (12, 0, 0, True, False, "recorded", "recorded"),
        }
        self.assertEqual(set(SCENES), set(expected))
        for scene in SCENES:
            with self.subTest(scene=scene):
                quality = lookahead(model, scene)
                outside = lookahead(model, scene, public=True)
                self.assertEqual(
                    set(outside), {"scene", "timeline", "synthetic", "cutoff", "visits"}
                )
                self.assertEqual(outside["timeline"], timeline)
                self.assertEqual(outside["cutoff"], quality["cutoff"])
                checks = quality["checks"]
                self.assertEqual(len(checks), 18)
                self.assertEqual({x["line"] for x in checks}, {"0006", "0021"})
                self.assertEqual(
                    {x["number"] for x in outside["visits"]}, set(range(1, 10))
                )
                ctx = context(model, scene)
                self.assertEqual(quality["plan_id"], ctx.frozen.id)
                actual = {}
                for row, exposed in zip(checks, outside["visits"], strict=True):
                    self.assertEqual(
                        set(exposed), {"aircraft", "number", "opening", "revalidation"}
                    )
                    self.assertEqual(exposed["aircraft"], row["aircraft"])
                    self.assertEqual(f"CHECK-{exposed['number']:02}", row["soi"])
                    for phase in ("opening", "revalidation"):
                        value = row[phase]
                        self.assertEqual(
                            exposed[phase],
                            {k: value[k] for k in ("at", "end", "status")},
                        )
                        if value["status"] == "firm":
                            actual[row["key"], phase] = (
                                value["at"],
                                value["end"],
                                value["crew"],
                            )
                        else:
                            self.assertFalse(value["crew"])
                self.assertEqual(
                    actual,
                    {
                        (t.assignment.job, t.phase): (
                            stamp(t.assignment.start),
                            stamp(t.assignment.end),
                            list(t.assignment.bemsids),
                        )
                        for t in ctx.frozen.appointments
                    },
                )
                first = next(x for x in checks if x["key"] == "A06-0000")
                observed = (
                    len(first["findings"]),
                    first["remaining"],
                    first["outstanding"],
                    bool(first["writeup"]),
                    first["can_validate"],
                    first["opening"]["status"],
                    first["revalidation"]["status"],
                )
                self.assertEqual(observed, expected[scene])
                self.assertEqual(first["reserve_minutes"], 60 * first["remaining"])
                for tag in first["findings"]:
                    if tag["resolved"]:
                        self.assertIsNone(tag["scheduled"])
                        self.assertFalse(tag["committed"])
                    self.assertEqual(tag["committed"], tag["job"] in ctx.commitments)

    def test_control(self):
        self.reconcile(replay(), "economics")

    def test_forward(self):
        self.reconcile(outlook(), "outlook")

    def test_inspection_authority(self):
        model = replay()
        ctx = context(model, "quiet")
        ledger = balances(model, "quiet", ctx)
        frozen = ctx.frozen
        first, *rest = frozen.appointments
        for change in (
            dict(start=first.assignment.start + 1),
            dict(crew=("other",)),
            dict(source_soi="CHECK-99"),
        ):
            changed = replace(first, assignment=replace(first.assignment, **change))
            with (
                self.subTest(change=change),
                self.assertRaisesRegex(ValueError, "differs"),
            ):
                visits(
                    replace(ctx, frozen=replace(frozen, appointments=(changed, *rest))),
                    ledger,
                )
        with self.assertRaisesRegex(ValueError, "firm visit"):
            visits(
                replace(ctx, frozen=replace(frozen, appointments=tuple(rest))), ledger
            )
        # A damaged revision is an unavailable publication. No fallback to an
        # unrelated shift or the other timeline, including in the public view.
        bad = replace(ctx, frozen=replace(frozen, inspection_revision="stale"))
        with patch("fleet_inspection.context", return_value=bad):
            for public in (False, True):
                with self.assertRaises(ArtifactError):
                    lookahead(model, "quiet", public=public)

    def test_internal_scope_and_public_arguments(self):
        quality = get(
            "economics/inspections", dict(scene="busy", level="team", unit="qa")
        )
        self.assertEqual(len(quality["checks"]), 18)
        for q in (dict(unit="qa"), dict(level="team", unit="qa"), dict(q="CHECK-02")):
            with self.assertRaises(ValueError):
                get("economics/visits", q)
        with self.assertRaises(ValueError):
            get(
                "economics/inspections",
                dict(scene="busy", level="team", unit="unknown"),
            )
