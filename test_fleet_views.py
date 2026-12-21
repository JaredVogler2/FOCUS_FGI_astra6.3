"""Compare the immutable dashboards with fresh computation and reject stale copies."""

from copy import copy, deepcopy
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import fleet_claims
import fleet_follow
import fleet_release
import fleet_views
import forward_release
from workload import SCENES, digest, encode


class OpeningViewTests(TestCase):
    def test_history_reuses_verified_openings_and_evicts_across_timelines(self):
        caches = (fleet_views.unpack, fleet_follow.opening, fleet_release.checked_dispatch)
        for cache in caches:
            cache.cache_clear()
            self.addCleanup(cache.cache_clear)

        def visit(replay, scene):
            view = fleet_views.read(replay, scene)
            self.assertIsNotNone(view)
            opening = fleet_follow.opening(replay, scene)
            frozen = replay.frozen(scene)
            self.assertEqual(opening.id, replay.row(scene)["plan_id"])
            self.assertEqual(frozen["id"], opening.id)
            return opening.id

        outlook = forward_release.replay()
        first = {cut: visit(outlook, cut) for cut in SCENES}
        misses = [cache.cache_info().misses for cache in caches]
        self.assertEqual(first, {cut: visit(outlook, cut) for cut in SCENES})
        self.assertEqual(misses, [cache.cache_info().misses for cache in caches])
        # A different timeline at the same cutoff must displace the least
        # recently used entry. Returning to the original rechecks its data.
        cut = SCENES[0]
        self.assertNotEqual(visit(fleet_release.replay(), cut), first[cut])
        self.assertEqual(visit(outlook, cut), first[cut])
        for cache, before in zip(caches, misses):
            self.assertEqual(cache.cache_info().currsize, len(SCENES))
            self.assertEqual(cache.cache_info().misses, before + 2)

    def test_focus_scans_only_assignments_and_returns_independent_lists(self):
        for model in (forward_release.replay(), fleet_release.replay()):
            with self.subTest(method=model.selected):
                with patch(
                    "fleet_release.focused", wraps=fleet_release.focused
                ) as check:
                    protected = model.page("busy", focus="protected")
                self.assertEqual(check.call_count, model.row("busy")["next_shift"])
                self.assertGreater(protected["total"], 0)
                rows = model.page("busy", status="Forecast", offset=50)["items"]
                before = deepcopy(rows)
                self.assertGreater(len(rows), 1)
                for field in ("crew", "bemsids"):
                    self.assertIsInstance(rows[0][field], list)
                    self.assertIsNot(rows[0][field], rows[1][field])
                    rows[0][field].append("local edit")
                self.assertEqual(rows[1:], before[1:])
                self.assertEqual(
                    model.page("busy", status="Forecast", offset=50)["items"], before
                )

    def test_index_rejects_missing_or_extra_preferences(self):
        for status, preference in (("Forecast", {"protected": True}), ("Committed", None)):
            item = dict(job="J1", status=status, preference=preference)
            snapshot = dict(
                source={},
                teams={"work": ["J1"]},
                groups=[dict(members=["work"], report={"open": 1}, effects={})],
                items=[item],
            )
            raw = encode(snapshot)
            with self.subTest(status=status), self.assertRaisesRegex(
                ValueError, "preferences differ"
            ):
                fleet_views.unpack(gzip.compress(raw), digest(raw), encode({}))

    def test_verified_selection_binds_all_suites_and_refresh(self):
        for policy, home, forward in [
            ("economics", fleet_release.ROOT, False),
            ("outlook", forward_release.ROOT, True),
        ]:
            with self.subTest(policy=policy):
                raw, expected = fleet_views.publication(home, forward=forward)
                self.assertEqual(fleet_views.STUDIES[policy], expected)
                verdict, heldout = fleet_views.published_choice(home, forward=forward)
                self.assertEqual(verdict, json.loads(raw["decision"]))
                self.assertEqual(heldout, json.loads(raw["heldout"]))
                # Even a benign whitespace change in a different suite must
                # miss the cache. The normal audit can still process that file.
                with TemporaryDirectory() as folder:
                    prefix = "" if forward else "fleet-"
                    root = Path(folder)
                    for name, data in raw.items():
                        (root / (prefix + name + ".json")).write_bytes(data)
                    for name in ("challenge_d", "refresh", "decision", "heldout"):
                        path = root / (prefix + name + ".json")
                        path.write_bytes(raw[name] + b" ")
                        self.assertIsNone(
                            fleet_views.published_choice(root, forward=forward)
                        )
                        path.write_bytes(raw[name])
                with patch(
                    "fleet_benchmark.implementation"
                    if not forward
                    else "forward_benchmark.implementation",
                    return_value="changed",
                ):
                    self.assertIsNone(
                        fleet_views.published_choice(home, forward=forward)
                    )

    def test_api_reuses_only_exact_audited_decisions_and_checks_prices(self):
        import fleet_study_view as studies

        for fn, check in [
            (studies.study, "fleet_study_view.verified_results"),
            (studies.projected_study, "forward_decision.report"),
        ]:
            with self.subTest(study=fn.__name__):
                original = fn()
                with patch(check, side_effect=AssertionError):
                    saved = fn.__wrapped__(published=True)
                self.assertEqual(saved, original)
                with (
                    patch("fleet_study_view.published_inputs", return_value=None),
                    patch(check, side_effect=ValueError("require full study")),
                    self.assertRaisesRegex(ValueError, "require full study"),
                ):
                    fn.__wrapped__(published=True)
        with patch(
            "fleet_study_view.checked_limits", side_effect=ValueError("bad bound")
        ):
            with self.assertRaisesRegex(ValueError, "bad bound"):
                studies.projected_study.__wrapped__(published=True)
            with self.assertRaisesRegex(ValueError, "bad bound"):
                studies.published_limits.__wrapped__()

    def test_changed_selection_requires_a_full_audit(self):
        with patch.dict(
            fleet_views.STUDIES, outlook="unmatched", economics="unmatched"
        ):
            with patch(
                "forward_release.summary", side_effect=ValueError("recheck ECD")
            ):
                with self.assertRaisesRegex(ValueError, "recheck ECD"):
                    forward_release.ForwardReplay()
            with patch(
                "fleet_study_view.study", side_effect=ValueError("recheck control")
            ):
                with self.assertRaisesRegex(ValueError, "recheck control"):
                    fleet_release.Replay()

    def test_inventory_and_rows_on_both_timelines(self):
        for model in (forward_release.replay(), fleet_release.replay()):
            view = fleet_views.read(model, "busy")
            self.assertIsNotNone(view)
            self.assertEqual(len(view.items), 50000)
            for query in [
                {},
                *(dict(focus=name) for name in fleet_release.FOCUS),
                dict(focus="critical", offset=50, status="Committed"),
                dict(status="Forecast", offset=500),
                dict(level="team", unit="qa"),
                dict(level="team", unit="work", offset=50),
                dict(level="superintendent", unit="Position 1", focus="critical"),
                dict(level="mbu", unit="Assembly", status="Committed"),
                dict(level="fgi", aircraft="A29", q="0141"),
            ]:
                with self.subTest(method=model.selected, query=query):
                    with patch("fleet_release.opening_view", return_value=None):
                        slow = model.page("busy", **query)
                    with patch.object(model, "_items", side_effect=AssertionError):
                        quick = model.page("busy", **query)
                    self.assertEqual(encode(slow), encode(quick))
                    self.assertEqual(slow, quick)
                    if quick["items"]:
                        quick["items"][0].clear()
                    if quick["scope"]:
                        quick["scope"].clear()
                    self.assertEqual(encode(model.page("busy", **query)), encode(slow))
            with self.assertRaises(ValueError):
                model.page("busy", level="superintendent", unit="Position 3")

    def test_tracker_recomputes_each_observation_and_scope(self):
        for replay in (fleet_release.replay(), forward_release.replay()):
            view = fleet_views.read(replay, "busy")
            self.assertEqual(
                encode(view.blockers),
                encode(fleet_follow.context(replay, "busy").blockers),
            )
            for minute, filters in [
                (0, {}),
                (464, dict(level="mbu", unit="Assembly")),
                (465, dict(level="team", unit="qa")),
                (465, {}),
                (479, {}),
                (480, dict(level="superintendent", unit="Position 1")),
            ]:
                with self.subTest(method=replay.selected, elapsed=minute, args=filters):
                    with patch("fleet_views.read", return_value=None):
                        original = fleet_follow.tracker(
                            replay, "busy", minute, **filters
                        )
                    with patch("fleet_follow.context", side_effect=AssertionError):
                        fast = fleet_follow.tracker(replay, "busy", minute, **filters)
                    self.assertEqual(encode(fast), encode(original))
                    self.assertEqual(fast["closed"], minute == 480)
                    self.assertEqual(fast["plan_id"], replay.row("busy")["plan_id"])
            with self.subTest("bad membership"):
                from dataclasses import replace

                broken = replace(view, preferences={})
                with patch("fleet_views.read", return_value=broken):
                    with self.assertRaisesRegex(ValueError, "differs from frozen"):
                        fleet_follow.tracker(replay, "busy", 480)

    def test_close_suggestions_match_original_graph_and_require_the_same_plan(self):
        for timeline, replay in [
            ("outlook", forward_release.replay()),
            ("economics", fleet_release.replay()),
        ]:
            payload = dict(
                scene="late",
                timeline=timeline,
                opening="busy",
                plan_id=replay.row("late")["plan_id"],
            )
            view = fleet_views.read(replay, "busy")
            with patch("fleet_views.read", return_value=None):
                original = fleet_claims.evaluate(replay, payload, [], hosted=True)
            with patch("fleet_claims.context", side_effect=AssertionError):
                quick = fleet_claims.evaluate(replay, payload, [], hosted=True)
            self.assertEqual(encode(quick), encode(original))
            self.assertTrue(any(t["delayed"] for t in quick["duties"]))
            duties = fleet_claims.assignment_index(replay, "busy")
            key = next(iter(duties))
            with patch.dict(view.links[key], plan_id="other"):
                with self.assertRaisesRegex(ValueError, "Different opening link"):
                    fleet_claims.evaluate(replay, payload, [], hosted=True)

    def test_responses_have_the_same_part_scope_and_network(self):
        replay = forward_release.replay()
        source = fleet_views.read(replay, "busy")
        self.assertTrue(source.links)
        for impact in source.effects[None]:
            for options in (
                {},
                dict(level="team", unit="qa"),
                dict(level="mbu", unit="Assembly"),
            ):
                with patch("forward_release.opening_view", return_value=None):
                    ref = replay.parts("busy", impact=impact, **options)
                with patch("forward_release.affected", side_effect=AssertionError):
                    actual = replay.parts("busy", impact=impact, **options)
                self.assertEqual(encode(actual), encode(ref))
                if actual["effect"]:
                    actual["effect"].clear()
                self.assertEqual(
                    encode(replay.parts("busy", impact=impact, **options)), encode(ref)
                )
        for key in source.links:
            direct = fleet_follow.job(replay, "busy", key)
            with patch("fleet_follow.job", side_effect=AssertionError):
                first = forward_release.get("outlook/job", dict(scene="busy", key=key))
            self.assertEqual(encode(first), encode(direct))
            first["node"].clear()
            self.assertEqual(
                encode(forward_release.get("outlook/job", dict(scene="busy", key=key))),
                encode(direct),
            )
        with self.assertRaises(ValueError):
            replay.parts("busy", impact="unverified")
        with self.assertRaises(ValueError):
            replay.parts("busy", impact=impact, offset=-1)

    def test_changed_input_file_or_cutoff_never_uses_pinned_view(self):
        replay = copy(forward_release.replay())
        self.assertIsNotNone(fleet_views.read(replay, "busy"))
        replay.rows = deepcopy(replay.rows)
        row = replay.row("busy")
        saved = row["crew_id"]
        row["crew_id"] = "0" * 64
        with self.assertLogs("fleet_views", "WARNING"):
            self.assertIsNone(fleet_views.read(replay, "busy"))
        row["crew_id"] = saved
        root, name = fleet_views.location(replay, "busy")
        data = (root / "shift-views" / (name + ".json.gz")).read_bytes()
        signature = digest(gzip.decompress(data))
        wrong = encode(fleet_views.inputs(replay, "quiet"))
        with self.assertRaisesRegex(ValueError, "another shift"):
            fleet_views.unpack(data, signature, wrong)
        with self.assertRaisesRegex(ValueError, "Unverified"):
            fleet_views.unpack(
                data, "0" * 64, encode(fleet_views.inputs(replay, "busy"))
            )
        with TemporaryDirectory() as tmp:
            here = Path(tmp)
            replay.home = here / "forward" / "fleet-artifacts"
            self.assertIsNone(fleet_views.read(replay, "busy"))
            (here / "shift-views").mkdir()
            (here / "shift-views" / "inventory.json").write_bytes(b"{}")
            with self.assertLogs("fleet_views", "WARNING"):
                self.assertIsNone(fleet_views.read(replay, "busy"))

    def test_rejected_projection_rebuilds_or_fails_closed(self):
        model = forward_release.replay()
        expected = model.page("busy", level="team", unit="qa")
        with patch("fleet_views.INVENTORY", "0" * 64):
            with self.assertLogs("fleet_views", "WARNING"):
                self.assertEqual(
                    encode(expected),
                    encode(model.page("busy", level="team", unit="qa")),
                )
            with (
                self.assertLogs("fleet_views", "WARNING"),
                patch.object(
                    model,
                    "_items",
                    side_effect=fleet_release.ArtifactError("unavailable"),
                ),
            ):
                with self.assertRaises(fleet_release.ArtifactError):
                    model.page("busy", level="team", unit="qa")
