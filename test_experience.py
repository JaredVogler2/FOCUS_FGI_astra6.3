"""A touch cannot change a task, excuse a hard rule or establish certification."""

import unittest
from dataclasses import replace
from datetime import date

from experience import Clock, History, TouchPolicy, free_slack, verify_schedule_priority
from fgi_scope import Result
from model import Booking, Case, Edge, Holding, Job, Person, Rule, Slot
from planner import solve
from verify import verify


def labor(counts, cutoff=100, covered=("A", "B"), sois=("J", "K")):
    history = []
    for (b, k), count in counts.items():
        history.extend(
            Clock(f"{b}-{k}-{i}", b, k, 2 * i, 2 * i + 1, 99) for i in range(count)
        )
    return History(
        cutoff, history, covered, sois, TouchPolicy(90, frozenset({"trade"}))
    )


def example(slack=30):
    roster = {
        name: Person(
            "trade", holdings=(Holding("task", 0, 600),), team="Blue", bemsid=name
        )
        for name in ("A", "B", "C", "D")
    }
    slot = Slot(110, 150, 0, frozenset({"Plane"}), roster)
    task = Job(
        "Plane",
        20,
        ("trade",),
        latest=130 + slack,
        requirements=(("task",),),
        team="Blue",
    )
    return Case(
        (Result("Plane", date(1970, 1, 1), ("J",), (), "in_scope"),),
        {"J": task},
        (slot,),
        100,
        "UTC",
        {"Plane": Rule(((0, 3),), "release")},
    )


class ClockTest(unittest.TestCase):
    def test_transaction_touches_as_of(self):
        x = Clock("t", "A", "J", 1, 4, 20)
        adjusted = replace(x, end=8, recorded=25)
        voided = replace(x, status="void", recorded=30)
        y = Clock("y", "A", "J", 10, 12, 25)
        for cutoff, count, minutes in (
            (19, 0, 0),
            (20, 1, 3),
            (24, 1, 3),
            (25, 2, 9),
            (30, 1, 2),
        ):
            h = History(cutoff, [voided, y, x, adjusted, x], ["A", "B"], ["J"])
            self.assertEqual(h.touches("A", "J"), count)
            self.assertEqual(sum(r["minutes"] for r in h.summary()), minutes)
            self.assertEqual(h.touches("B", "J"), 0)
            self.assertIsNone(h.touches("C", "J"))
            self.assertIsNone(h.touches("A", "K"))

    def test_bad_labor(self):
        x = Clock("t", "A", "J", 1, 4, 20)
        for bad in (
            dict(end=1),
            dict(end=21),
            dict(transaction=""),
            dict(status="unverified"),
            dict(end=5),
            dict(bemsid="B", recorded=30),
        ):
            with self.assertRaises(ValueError):
                History(50, [x, replace(x, **bad)], ["A", "B"], ["J"])
        with self.assertRaises(ValueError):
            TouchPolicy(-1)


class PreferenceTest(unittest.TestCase):
    def test_strict_boundary_and_unknowns(self):
        h = labor({("A", "J"): 2, ("B", "J"): 5}, covered=("A", "B", "C", "D"))
        for slack, expected in ((89, "B"), (90, "C"), (91, "C")):
            c = example(slack)
            before = solve(c)
            plan = solve(c, experience=h)
            self.assertEqual(plan.work, [Booking("J", 110, (expected,))])
            self.assertEqual(free_slack(c, plan)["J"], slack)
            verify_schedule_priority(c, before, plan)
        c = replace(example(), rules={})
        self.assertEqual(solve(c, experience=h).work, solve(c).work)
        self.assertEqual(
            solve(c, experience=h).crew_choices["J"]["mode"], "Unknown slack"
        )
        plan = solve(example(91), experience=labor({("A", "J"): 4}, covered=("A",)))
        self.assertEqual(plan.work[0].crew, ("A",))
        with self.assertRaises(ValueError):
            solve(example(), experience=labor({}, cutoff=101))

    def test_team_shift_certification_and_availability_before_exposure(self):
        h = labor({("B", "J"): 12})
        for name, change in (
            ("other team", dict(team="Red")),
            ("unresolved team", dict(team=None)),
            ("unresolved employee", dict(bemsid=None)),
            ("wrong trade", dict(pool="other")),
            ("expired", dict(holdings=(Holding("task", 100, 129),))),
            ("inactive", dict(holdings=(Holding("task", 100, 140, False),))),
            ("no certification", dict(holdings=())),
            ("insufficient hours", dict(budget=19)),
            ("late arrival", dict(valid_from=111)),
            ("off shift", None),
        ):
            with self.subTest(case=name):
                c = example()
                roster = c.slots[0].roster.copy()
                if change is None:
                    del roster["B"]
                else:
                    roster["B"] = replace(roster["B"], **change)
                # B is on the next shift, even if absent now.
                c = replace(
                    c,
                    slots=(
                        replace(c.slots[0], roster=roster),
                        replace(c.slots[0], start=500, end=540, shift=1),
                    ),
                )
                plan = solve(c, experience=h)
                self.assertEqual(plan.work, [Booking("J", 110, ("A",))])
                with self.assertRaises(ValueError):
                    verify(c, replace(plan, work=[Booking("J", 110, ("B",))]))
        c = example()
        c = replace(c, slots=(replace(c.slots[0], external=(("B", "outside"),)),))
        self.assertEqual(solve(c, experience=h).work[0].crew, ("A",))

    def test_protected_and_same_slot_swap(self):
        c = example()
        h = labor({("B", "J"): 8, ("B", "K"): 3})
        c = replace(
            c,
            jobs={**c.jobs, "K": replace(c.jobs["J"], latest=400)},
            rows=(replace(c.rows[0], open_jobs=("J", "K")),),
        )
        baseline = solve(c)
        preferred = solve(c, experience=h)
        self.assertEqual([x.crew for x in baseline.work], [("A",), ("B",)])
        self.assertEqual([x.crew for x in preferred.work], [("B",), ("A",)])
        verify_schedule_priority(c, baseline, preferred)
        locked = replace(c, locks=(Booking("K", 110, ("B",)),))
        self.assertEqual(solve(locked, experience=h).work, solve(locked).work)
        with self.assertRaises(ValueError):
            verify_schedule_priority(
                c, baseline, replace(preferred, work=[Booking("J", 111, ("B",))])
            )
        with self.assertRaises(ValueError):
            verify_schedule_priority(
                c, baseline, replace(preferred, penalties={"Plane": 99})
            )

    def test_precedence_controls_slack_and_identity(self):
        c = example(300)
        c = replace(
            c,
            jobs={**c.jobs, "K": replace(c.jobs["J"], parents=(Edge("J"),))},
            slots=(*c.slots, replace(c.slots[0], start=160, end=210)),
            rows=(replace(c.rows[0], open_jobs=("J", "K")),),
        )
        p = solve(c, experience=labor({("B", "J"): 4}))
        self.assertEqual(p.crew_choices["J"]["slack_minutes"], 30)
        self.assertEqual(p.work[0].crew, ("B",))
        self.assertEqual(p.work[1].start, 160)
        c.slots[0].roster["B"] = replace(c.slots[0].roster["B"], bemsid="A")
        with self.assertRaisesRegex(ValueError, "ambiguous mechanic"):
            solve(c)

    def test_same_named_trade_does_not_fill_missing_team(self):
        c = example()
        c = replace(c, jobs={"J": replace(c.jobs["J"], team="trade")})
        s = c.slots[0]
        p = {k: replace(v, team="trade") for k, v in s.roster.items()}
        p["A"] = replace(p["A"], team=None)
        c = replace(c, slots=(replace(s, roster=p),))
        h = labor({("A", "J"): 25, ("B", "J"): 2})
        result = solve(c, experience=h)
        self.assertEqual(result.work, [Booking("J", 110, ("B",))])
        with self.assertRaises(ValueError):
            verify(c, replace(result, work=[Booking("J", 110, ("A",))]))

    def test_no_forecast_crew_displacement(self):
        c = example(400)
        c = replace(
            c,
            jobs={"J": replace(c.jobs["J"], earliest=230)},
            slots=(*c.slots, replace(c.slots[0], start=230, end=300, shift=1)),
        )
        original = solve(c)
        self.assertEqual(original.work, [Booking("J", 230, ("A",))])
        other = replace(original, work=[Booking("J", 230, ("B",))])
        verify(c, other)
        with self.assertRaisesRegex(ValueError, "forecast assignment"):
            verify_schedule_priority(c, original, other)
