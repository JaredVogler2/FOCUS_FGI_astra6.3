"""Checks on supplied future production shifts in the synthetic extension."""

from dataclasses import replace
from datetime import datetime, timedelta
from itertools import islice
from unittest import TestCase
from zoneinfo import ZoneInfo

from etrac import Operation
from fleet_cases import row
from fleet_intake import staffing
from fleet_source import CAL, SCENES, ZONE
from forward_projection import project
from forward_solver import solve
from forward_source import Cut, PAGE, continuation
from forward_supply import Release, local
from model import Job, admit
from test_forward_projection import fitting
from workload import assemble


def sample(scene="busy", release=None, part=None):
    i = SCENES.index(scene)
    cut = CAL.cutoff(i)
    plane = row("A", ["fit"])
    if release:
        plane = replace(plane, active_constraints=("review",))
    job = Job("A", 60, team="work", tool="kit", requirements=(("special",),))
    raw = assemble(cut, (plane,), {"fit": job}, {}, calendar=CAL)
    settings = dict(scarce=(12, 3), tool_count=4, structure={"observations": True})
    case = replace(raw, slots=staffing(raw, settings, i), zone=ZONE)
    material = [fitting(part, key="fit", cutoff=cut)] if part else []
    holds = [Release("A", "review", cut, release)] if release else []
    view = project(case, material, {"fit": Operation("0001", "fit")}, holds)
    return Cut(view, None, {}, settings)


class ContinuationTests(TestCase):
    def test_extended_calendar_is_source_specific_and_leaves_prior_shifts_untouched(
        self,
    ):
        take = sample()
        case = take.view.physical
        before = case.slots
        page = next(continuation(take, "busy"))
        self.assertEqual(len(page), PAGE * 3)
        self.assertEqual(page[0].shift, 160)
        self.assertEqual(page[0].start, case.cutoff + 160 * 480 + 15)
        self.assertEqual(page[-1].shift, 160 + PAGE - 1)
        self.assertIs(case.slots, before)
        self.assertEqual(page[0].tools, {"kit": 4, "gauge": 2})
        self.assertEqual(page[0].allowed, frozenset({"A"}))
        self.assertEqual(page[0].external, ((CAL.person(162, 0), "outside"),))
        self.assertEqual(page[1].external, ())
        self.assertEqual(page[0].roster[CAL.person(162, 168)].team, "observation")
        self.assertFalse(set(page[0].roster) & set(page[3].roster))
        admit(replace(case, slots=before + page))
        with self.assertRaisesRegex(ValueError, "Wrong roster source"):
            next(continuation(take, "late"))

    def test_beyond_spring_change_a_late_hold_outlasts_the_capped_part(self):
        cut = CAL.cutoff(2)
        zone = ZoneInfo(ZONE)
        opens = int(datetime(2031, 3, 17, 6, tzinfo=zone).timestamp() // 60)
        take = sample(release=opens, part=cut + 95 * 1440)
        self.assertEqual(take.view.parts[0].used, cut + 21 * 1440)
        result = solve(
            take.view, "baseline", calendars=islice(continuation(take, "busy"), 2)
        )
        self.assertTrue(result.publishable)
        row = result.checked.forecast.work[0]
        self.assertEqual(row.start, opens + 15)
        self.assertEqual(len(row.crew), 1)
        self.assertIn(row.crew[0], {CAL.person(2, n) for n in (12, 13, 14)})
        self.assertEqual(result.checked.firm.work, [])
        self.assertGreater(result.checked.forecast.total, 0)

    def test_calendar_rotations_observe_both_seasonal_changes(self):
        take = sample("quiet")
        source = continuation(take, "quiet")
        cut = local(take.view.physical.cutoff, ZONE)
        durations = set()
        last_end = take.view.physical.slots[-1].end
        for slots in islice(source, 14):
            for i in range(0, len(slots), 3):
                first, second, third = slots[i : i + 3]
                opening = cut + timedelta(hours=8 * first.shift)
                closing = opening + timedelta(hours=8)
                durations.add((closing.timestamp() - opening.timestamp()) // 60)
                self.assertGreaterEqual(first.start, last_end)
                self.assertEqual(
                    local(first.start, ZONE), opening + timedelta(minutes=15)
                )
                self.assertEqual(first.shift, second.shift)
                self.assertEqual(first.shift, third.shift)
                self.assertGreater(third.end, third.start)
                self.assertLessEqual(third.end * 60, closing.timestamp())
                self.assertLess(third.last_start * 60, closing.timestamp())
                last_end = third.end
        self.assertEqual(durations, {420, 480, 540})
