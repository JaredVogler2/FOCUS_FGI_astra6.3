"""Reconcile reporting units to the independent source, shift roster and job list."""

from collections import Counter
from itertools import chain
from unittest import TestCase

from fleet_follow import context
from fleet_source import SCENES
import fleet_release
import forward_release


class FleetOrganizations(TestCase):
    def test_arrival_reporting(self):
        self.reconcile(forward_release.replay(), forward_release.get, "outlook")

    def test_control_reporting(self):
        self.reconcile(fleet_release.replay(), fleet_release.get, "economics")

    def reconcile(self, model, get, timeline):
        def read(scene, **query):
            return get(timeline + "/forecast", dict(scene=scene, **query))

        for scene in SCENES:
            with self.subTest(scene=scene, timeline=timeline):
                identity = get(timeline, dict(scene=scene))
                opening = get(timeline + "/dispatch", dict(scene=scene))
                summary = identity["reporting"]
                position = f"Position {identity['shift_number']}"
                self.assertEqual(summary["units"]["superintendent"], [position])
                self.assertEqual(summary["units"]["mbu"], ["Assembly", "Inspection"])
                self.assertEqual(summary["units"]["team"], ["qa", "work"])
                original = read(scene)
                self.assertIsNone(original["scope"])
                all_groups = read(scene, level="fgi")
                full = all_groups["scope"]
                self.assertEqual(full["open"], original["total"])
                self.assertEqual(original["items"], all_groups["items"])
                for metric in (
                    "open",
                    "rework",
                    "baseline",
                    "blocked",
                    "next_shift",
                    "protected",
                    "appointments",
                    "crew",
                ):
                    self.assertEqual(full[metric], identity[metric], metric)
                self.assertEqual(
                    full["conditional_sois"],
                    identity.get("availability", {}).get("conditional_sois", 0),
                )
                self.assertEqual(
                    full["organization_model"], summary["organization_model"]
                )
                all_pos = read(scene, level="superintendent", unit=position)
                self.assertEqual(
                    all_pos["scope"], dict(full, level="superintendent", unit=position)
                )
                # Frozen source includes out-of-scope aircraft. Only count
                # real operations on aircraft admitted by the cutoff.
                ctx = context(model, scene)
                admitted = {r.aircraft for r in ctx.case.rows if r.status == "in_scope"}
                source = {
                    k: ctx.case.jobs[k]
                    for k, air in ctx.frozen.source.open_work
                    if air in admitted
                }
                self.assertEqual(len(source), full["open"])
                groups = []
                for team, mbu in [("qa", "Inspection"), ("work", "Assembly")]:
                    filters = dict(level="team", unit=team)
                    result = read(scene, **filters)
                    report = result["scope"]
                    groups.append(report)
                    expected = {k: j for k, j in source.items() if j.team == team}
                    self.assertEqual(
                        report["aircraft"],
                        dict(Counter(x.aircraft for x in expected.values())),
                    )
                    self.assertEqual(
                        report["conditional_sois"],
                        len(expected.keys() & ctx.conditional),
                    )
                    self.assertEqual(report["open"], len(expected))
                    self.assertTrue(all(x["job"] in expected for x in result["items"]))
                    self.assertEqual(
                        report["next_shift"],
                        len([a for a in opening["assignments"] if a["team"] == team]),
                    )
                    self.assertEqual(
                        report["appointments"],
                        len([a for a in opening["appointments"] if a["team"] == team]),
                    )
                    equivalent = read(scene, level="mbu", unit=mbu)
                    self.assertEqual(result["items"], equivalent["items"])
                    self.assertEqual(
                        equivalent["scope"], dict(report, level="mbu", unit=mbu)
                    )
                    self.assertEqual(result["plan_id"], opening["plan_id"])
                    self.assertEqual(
                        result["forecast_revision"], identity["forecast_revision"]
                    )
                    matches = read(scene, status="Committed", **filters)
                    self.assertEqual(matches["total"], report["next_shift"])
                    self.assertEqual(matches["scope"], report)
                    if timeline == "outlook":
                        self.assertEqual(
                            read(scene, status="Conditional", **filters)["total"],
                            report["conditional_sois"],
                        )
                        for part in identity["availability"]["parts"]:
                            item = part["impact"]
                            trace = get(
                                "outlook/parts",
                                dict(scene=scene, impact=item, **filters),
                            )
                            self.assertEqual(trace["scope"], report)
                            self.assertEqual(
                                trace["availability"], identity["availability"]
                            )
                            effect = trace["effect"]
                            if item in report["parts"]:
                                self.assertEqual(effect["total"], report["parts"][item])
                                self.assertTrue(
                                    all(r["key"] in expected for r in effect["items"])
                                )
                            else:
                                self.assertIsNone(effect)
                    if scene == "busy":
                        # Force multiple pages and intersect time, unit and
                        # query filters. Unselected rows never consume a slot.
                        page2 = read(scene, offset="50", **filters)
                        self.assertEqual(page2["offset"], 50)
                        visible = list(chain(result["items"], page2["items"]))
                        self.assertEqual(len({x["job"] for x in visible}), 100)
                        self.assertTrue(all(x["job"] in expected for x in visible))
                        sample = visible[-1]
                        self.assertEqual(
                            read(
                                scene,
                                q=sample["job"],
                                aircraft=sample["aircraft"],
                                **filters,
                            )["items"],
                            [sample],
                        )
                        other = next(
                            k for k in source if k not in expected and "-CI-" not in k
                        )
                        self.assertFalse(read(scene, q=other, **filters)["items"])
                        self.assertEqual(
                            get(timeline + "/tracker", dict(scene=scene, **filters))[
                                "planned"
                            ],
                            report["next_shift"],
                        )
                for k in (
                    "next_shift",
                    "appointments",
                    "protected",
                    "open",
                    "baseline",
                    "rework",
                    "conditional_sois",
                ):
                    self.assertEqual(sum(g[k] for g in groups), full[k], k)
                for k in (
                    "parts",
                    "holds",
                    "aircraft",
                    "blocked",
                    "conditional_by_aircraft",
                ):
                    self.assertEqual(
                        Counter(groups[0][k]) + Counter(groups[1][k]), full[k], k
                    )
                for goal in ("critical", "development"):
                    for k, n in full["crew"][goal].items():
                        self.assertEqual(sum(g["crew"][goal][k] for g in groups), n)
                # Read models are immutable even when callers mutate a response.
                groups[0]["aircraft"].clear()
                self.assertTrue(
                    read(scene, level="team", unit="qa")["scope"]["aircraft"]
                )
                self.assertEqual(original, read(scene))
                self.assertEqual(identity, get(timeline, dict(scene=scene)))
                self.assertEqual(
                    opening, get(timeline + "/dispatch", dict(scene=scene))
                )

        for case in (
            dict(unit="qa"),
            dict(level="mbu", unit="qa"),
            dict(level="team"),
            dict(level="team", unit=[]),
            dict(level="fgi", unit="unknown"),
            dict(level="superintendent", unit="Position 3"),
            dict(level="position", unit="Position 1"),
        ):
            with self.subTest(bad_filter=case), self.assertRaises(ValueError):
                read("busy", **case)
