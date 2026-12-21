"""Complete late work without silently extending authority or work windows."""

from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch

from etrac import Operation
from fleet_cases import DUE, shared, technician
from fleet_crew import Evidence
from fleet_oracle import exact
from fleet_search import SearchPolicy, optimize
from forward_solver import schedule, tiny_domains
from forward_supply import Release
from model import Edge, Holding, PenaltyClock, Rule, Slot
from test_forward_projection import INDEX, fitting, linked


def chain(count=177):
    origin = shared({"A": Rule(((0, 1),), "release")}, turns=1)
    names = [f"op-{x:04}" for x in range(count)]
    jobs = {
        key: replace(origin.jobs["A"], parents=(Edge(names[i - 1]),) if i else ())
        for i, key in enumerate(names)
    }
    return replace(
        origin, rows=(replace(origin.rows[0], open_jobs=tuple(names)),), jobs=jobs
    )


def rotation(start, stop, *, qualified=True):
    roster = shared({"A": Rule(((0, 1),), "release")}, turns=1).slots[0].roster
    slots = []
    for i in range(start, stop):
        t = DUE + i * 480
        auth = Holding("fit", t, t + 480, active=qualified)
        duty = roster | {"Tech": replace(roster["Tech"], holdings=(auth,))}
        slots.append(Slot(t + 15, t + 90, i, frozenset("A"), duty, {"fixture": 1}))
    return tuple(slots)


class ThroughCompletion(TestCase):
    def test_exhausts_original_160_shifts_then_extends_until_last_operation(self):
        c = replace(chain(), slots=rotation(0, 160))
        first = schedule(c, "baseline")
        self.assertEqual(first.conclusion, "NO_PLACEMENT_WITH_AVAILABLE_CALENDARS")
        self.assertEqual(len(first.checked.forecast.blocked), 17)
        self.assertIsNone(first.checked.forecast.total)
        longer = schedule(
            c, "search", calendars=[rotation(160, 168), rotation(168, 192)]
        )
        self.assertTrue(longer.publishable)
        self.assertEqual([a.remaining for a in longer.attempts], [17, 9, 0])
        self.assertEqual(len(longer.checked.forecast.work), 177)
        self.assertEqual(longer.checked.forecast.total, 176 * 480 + 75)
        self.assertEqual(len(c.slots), 160)

    def test_date_cap_is_a_release_not_an_aircraft_finish_deadline(self):
        c = replace(chain(7), slots=rotation(0, 2))
        record = fitting(DUE + 100 * 1440, key="op-0000")
        solution = schedule(
            c,
            "search",
            material=[record],
            index={"op-0000": Operation("0001", "op-0000")},
            calendars=[rotation(2, 60), rotation(60, 69), rotation(69, 72)],
        )
        self.assertTrue(solution.publishable)
        self.assertEqual(solution.checked.forecast.work[0].start, DUE + 21 * 1440 + 15)
        self.assertEqual(solution.checked.forecast.total, 69 * 480 + 75)
        self.assertFalse(solution.checked.firm.work)
        self.assertEqual(len(solution.checked.conditional), 7)

    def test_hold_release_beyond_original_horizon_and_no_premature_dispatch(self):
        c = replace(chain(10), slots=rotation(0, 160))
        c = replace(c, rows=(replace(c.rows[0], active_constraints=("Review",)),))
        release = Release("A", "Review", DUE, DUE + 180 * 480)
        result = schedule(c, "search", holds=[release], calendars=[rotation(160, 200)])
        self.assertTrue(result.publishable)
        self.assertEqual(result.checked.forecast.work[0].start, DUE + 180 * 480 + 15)
        self.assertLess(result.checked.forecast.work[-1].start, DUE + 190 * 480)
        self.assertEqual(result.checked.firm.work, [])

    def test_no_extend_of_expired_certification_or_source_calendar(self):
        c = replace(chain(4), slots=rotation(0, 2))
        result = schedule(c, "baseline", calendars=[rotation(2, 7, qualified=False)])
        self.assertFalse(result.publishable)
        self.assertEqual(result.conclusion, "NO_PLACEMENT_WITH_AVAILABLE_CALENDARS")
        self.assertEqual(len(result.checked.forecast.work), 2)
        with self.assertRaisesRegex(ValueError, "later shift"):
            schedule(c, "baseline", calendars=[rotation(1, 3)])
        late = replace(c.jobs["op-0003"], latest=DUE + 2 * 480)
        result = schedule(
            replace(c, jobs=c.jobs | {"op-0003": late}),
            "baseline",
            calendars=[rotation(2, 10)],
        )
        self.assertFalse(result.publishable)
        self.assertIsNone(result.checked.forecast.finish["A"])

    def test_pruning_preserves_every_exact_schedule_across_edge_types(self):
        c = shared(
            {"A": Rule(((0, 1),), "release"), "B": Rule(((0, 5),), "release")}, turns=4
        )
        slots = []
        for slot in c.slots:
            team = slot.roster | {
                "C": technician("C"),
                "D": technician("D", cert="other"),
            }
            slots.append(replace(slot, roster=team, tools={"fixture": 2}))
        for kind in ("FS", "SS", "FF", "SF", "AFTER", "SAME", "OVERLAP"):
            for lag in (-60, 0, 90) if len(kind) == 2 else (0,):
                j = replace(c.jobs["B"], parents=(Edge("A", kind, lag),), minutes=45)
                case = replace(c, jobs=c.jobs | {"B": j}, slots=tuple(slots))
                restricted, needs_later = tiny_domains(case, SearchPolicy())
                with self.subTest(kind=kind, lag=lag):
                    self.assertFalse(needs_later)
                    first, second = exact(case), exact(restricted)
                    self.assertGreater(first.feasible, 0)
                    self.assertEqual(first.status, second.status)
                    self.assertEqual(first.feasible, second.feasible)
                    self.assertEqual(first.lower_bound, second.lower_bound)

    def test_unconfirmed_tariff_is_separate_from_completion(self):
        c = linked()
        c = replace(
            c,
            rules=c.rules
            | {"B": Rule(((0, 5),), "release", clock=PenaltyClock("unconfirmed"))},
        )
        result = schedule(
            c,
            "search",
            material=[fitting(DUE + 30)],
            index=INDEX,
            evidence=Evidence(DUE, []),
        )
        self.assertTrue(result.publishable)
        self.assertIsNotNone(result.checked.forecast.finish["B"])
        self.assertIsNone(result.checked.forecast.penalties["B"])
        self.assertIsNone(result.checked.forecast.total)

    def test_missing_ecd_does_not_activate_a_hypothetical_calendar(self):
        def unexpected():
            raise AssertionError(
                "Missing data does not justify new calendar assumptions"
            )
            yield

        result = schedule(
            linked(),
            "search",
            material=[fitting(None)],
            index=INDEX,
            calendars=unexpected(),
        )
        self.assertFalse(result.publishable)
        self.assertEqual(result.conclusion, "UNRESOLVED_HARD_INPUTS")
        self.assertEqual(len(result.checked.forecast.blocked), 3)

    def test_tiny_tight_window_recovery_has_no_false_savings(self):
        # Same aircraft. Only a particular within-aircraft order is feasible.
        c = shared({"A": Rule(((0, 1),), "release")}, turns=2)
        j = c.jobs["A"]
        c = replace(
            c,
            jobs={"A": j, "B": replace(j, latest=DUE + 75)},
            rows=(replace(c.rows[0], open_jobs=("A", "B")),),
        )
        self.assertEqual(list(optimize(c, "baseline").plan.blocked), ["B"])
        recovered = schedule(c, "baseline")
        self.assertEqual(recovered.economic.selected, "required coverage")
        self.assertTrue(recovered.checked.complete)
        self.assertIsNone(recovered.economic.trials[-1].delta)

    def test_timeout_is_explicit_and_never_certifies_an_incomplete_shift(self):
        c = replace(chain(30), slots=rotation(0, 2))
        first = optimize(c, "baseline")
        with patch("forward_solver.optimize", side_effect=[first, TimeoutError()]):
            result = schedule(c, "baseline", calendars=[rotation(2, 40)])
        self.assertFalse(result.publishable)
        self.assertEqual(result.conclusion, "SEARCH_LIMIT")
        self.assertEqual(result.checked.forecast.work, first.plan.work)
        self.assertEqual(result.checked.projection.physical.slots, c.slots)
