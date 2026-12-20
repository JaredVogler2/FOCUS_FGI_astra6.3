import unittest
from dataclasses import replace
from datetime import datetime
from zoneinfo import ZoneInfo

from fgi_scope import Event, evaluate
from model import Booking, Edge, Job, Person, Rule, Slot
from planner import decode, solve
from replay import example
from verify import verify


def pair():
    c = example(0)
    return replace(c, rows=tuple(r for r in c.rows if r.aircraft in "AB"))


class Replay(unittest.TestCase):
    def test_history(self):
        before, entry, after = map(example, [-1, 0, 1])
        self.assertFalse(solve(before).work)
        self.assertEqual(entry.rows[0].open_jobs, ("a1", "a2"))
        self.assertFalse(entry.rows[0].active_constraints)
        self.assertEqual(entry.rows[2].active_constraints, ("stop",))
        p = solve(entry)
        self.assertEqual(p.blocked["c"], "hold")
        self.assertIsNone(p.total)
        self.assertFalse([b for b in p.work if b.start == entry.slots[1].start])
        q = solve(after)
        self.assertEqual(q.blocked, {"waiting": "external or missing predecessor"})
        self.assertNotIn("a1", [b.key for b in q.work])
        self.assertEqual(after.rows[3].status, "unknown_date")

    def test_economics(self):
        c = pair()
        other = decode(c, ["B", "A"])
        verify(c, other)
        p = solve(c)
        self.assertEqual((other.total, p.total), (900, 90))
        self.assertEqual([b.key for b in p.work], ["a1", "a2", "b"])
        rules = dict(c.rules, B=Rule(((0, 1), (60, 3)), "handoff", 30))
        self.assertEqual(solve(replace(c, rules=rules)).total, 240)
        self.assertIsNone(solve(replace(c, rules={})).total)
        p.penalties["B"] = 0
        with self.assertRaisesRegex(ValueError, "economics"):
            verify(c, p)

    def test_fold(self):
        t = datetime(2030, 11, 3, 1, 30, tzinfo=ZoneInfo("America/New_York"))
        events = [
            Event(t, 1, "A", "open_job", "j"),
            Event(t.replace(fold=1), 1, "A", "complete_job", "j"),
        ]
        self.assertEqual(evaluate(events, t, "UTC")[0].open_jobs, ("j",))
        self.assertFalse(evaluate(events, t.replace(fold=1), "UTC")[0].open_jobs)

    def test_input(self):
        c = pair()
        for bad in [
            replace(c, rows=c.rows * 2),
            replace(c, jobs={}),
            replace(c, slots=c.slots * 2),
            replace(c, rules={"A": Rule((), "release")}),
            replace(c, completed={"a1": (0, 1)}),
        ]:
            with self.assertRaises(ValueError):
                solve(bad)

    def test_lock(self):
        c = pair()
        first = Booking("b", c.cutoff, ("two",))
        locked = replace(c, locks=(first,))
        self.assertEqual(solve(locked).work[0], first)
        with self.assertRaisesRegex(ValueError, "protected"):
            verify(locked, solve(c))
        with self.assertRaisesRegex(ValueError, "protected"):
            solve(replace(locked, jobs=dict(c.jobs, b=Job("B", hold=True))))

    def test_parts(self):
        c = pair()
        d = replace(
            c,
            jobs=dict(c.jobs, a1=Job("A", parts=("p", "q"))),
            receipts=frozenset({"p"}),
        )
        self.assertEqual(solve(d).blocked["a1"], "parts")
        with self.assertRaisesRegex(ValueError, "parts"):
            verify(d, solve(c))
        self.assertFalse(solve(replace(d, receipts=frozenset("pq"))).blocked)

    def test_graph(self):
        c = pair()
        for kind in ["FS", "SS", "FF", "SF", "AFTER"]:
            e = Edge("a1", kind, -10 if len(kind) == 2 else 0)
            d = replace(c, jobs=dict(c.jobs, a2=Job("A", parents=(e,))))
            self.assertFalse(solve(d).blocked)
        for kind in ["SAME", "OVERLAP"]:
            d = replace(c, jobs=dict(c.jobs, a2=Job("A", parents=(Edge("a1", kind),))))
            self.assertIn("a2", solve(d).blocked)
            with self.assertRaisesRegex(ValueError, "edge"):
                verify(d, solve(c))
        cyclic = replace(c, jobs=dict(c.jobs, a1=Job("A", parents=(Edge("a2"),))))
        self.assertEqual(set(solve(cyclic).blocked), {"a1", "a2"})

    def test_calendar(self):
        c = pair()
        s = c.slots[0]
        for bad in [
            replace(s, allowed=frozenset()),
            replace(s, last_start=s.start - 1),
            replace(s, end=s.start + 89),
        ]:
            d = replace(c, slots=(bad,))
            self.assertFalse(solve(d).work)
            with self.assertRaisesRegex(ValueError, "calendar"):
                verify(d, solve(c))
        d = replace(c, slots=(replace(s, last_start=s.start),))
        self.assertEqual(len(solve(d).work), 1)

    def test_crew(self):
        c = pair()
        for n in [0, 1, 2, 10]:
            r = {str(i): Person("work") for i in range(n)}
            s = replace(c.slots[0], roster=r)
            d = replace(c, slots=(s,))
            self.assertEqual(len(solve(d).work), min(2, n * 85 // 100))
        bad = {x: Person("work", valid_until=c.cutoff + 89) for x in ["one", "two"]}
        d = replace(c, slots=(replace(c.slots[0], roster=bad),))
        self.assertFalse(solve(d).work)
        with self.assertRaisesRegex(ValueError, "qualification"):
            verify(d, solve(c))
        j = Job("A", roles=("work", "work"))
        self.assertIn("a1", solve(replace(c, jobs=dict(c.jobs, a1=j))).blocked)

    def test_travel(self):
        c = pair()

        def scenario(duration, budget):
            r = {k: Person("work", budget=budget) for k in ["one", "two"]}
            slots = tuple(
                Slot(
                    c.cutoff + i * 120, c.cutoff + (i + 1) * 120, 0, frozenset("AB"), r
                )
                for i in range(3)
            )
            locks = tuple(
                Booking(k, s.start, ("one",)) for k, s in zip(["a1", "b", "a2"], slots)
            )
            return replace(
                c, slots=slots, locks=locks, jobs=dict(c.jobs, a1=Job("A", duration))
            )

        p = solve(scenario(105, 315))
        for bad in [scenario(106, 430), scenario(105, 314)]:
            with self.assertRaises(ValueError):
                solve(bad)
            with self.assertRaisesRegex(ValueError, "transfer|budget"):
                verify(bad, p)

    def test_tool_and_inspector(self):
        c = pair()
        jobs = dict(
            c.jobs,
            b=Job("B", 45, ("qa",), tool="gauge"),
            a2=Job("A", parents=(Edge("a1"), Edge("b"))),
        )
        roster = dict(c.slots[0].roster, q=Person("qa"), r=Person("qa"))
        d = replace(
            c, jobs=jobs, slots=tuple(replace(s, roster=roster) for s in c.slots)
        )
        self.assertEqual(set(solve(d).blocked), {"a2", "b"})
        good = replace(d, slots=(replace(d.slots[0], tools={"gauge": 1}), *d.slots[1:]))
        p = solve(good)
        self.assertFalse(p.blocked)
        with self.assertRaisesRegex(ValueError, "tool"):
            verify(d, p)


class Adversarial(unittest.TestCase):
    def test_certification(self):
        from model import Holding

        c = pair()
        t = c.cutoff
        job = Job("A", requirements=(("a", "b"), ("c",)))

        def scenario(certs):
            roster = {n: Person("work", holdings=certs) for n in ["one", "two"]}
            return replace(
                c,
                jobs=dict(c.jobs, a1=job),
                slots=tuple(replace(s, roster=roster) for s in c.slots),
            )

        valid = Holding("c", t, t + 90)
        p = solve(scenario((valid, Holding("b", t, t + 90))))
        self.assertFalse(p.blocked)
        for certs in [
            (valid,),
            (valid, Holding("a", t, t + 90, False)),
            (valid, Holding("a", t, t + 45), Holding("b", t + 45, t + 90)),
        ]:
            d = scenario(certs)
            self.assertIn("a1", solve(d).blocked)
            with self.assertRaisesRegex(ValueError, "certification"):
                verify(d, p)
        self.assertIn(
            "a1",
            solve(
                replace(c, jobs=dict(c.jobs, a1=Job("A", requirements=None)))
            ).blocked,
        )

    def test_reject_malformed_locked_predecessor(self):
        c = pair()
        with self.assertRaisesRegex(ValueError, "protected"):
            solve(replace(c, locks=(Booking("a2", c.cutoff, ("one",)),)))

    def test_corruptions(self):
        c = pair()
        p = solve(c)
        first, second, last = p.work
        for corrupt, reason in [
            ([first, second, replace(last, start=first.start)], "overlap"),
            (
                [first, second, replace(last, start=first.start, crew=("two",))],
                "activation",
            ),
            ([replace(first, crew=("one", "one")), second, last], "crew size"),
            ([first, second, last, last], "census"),
        ]:
            with self.assertRaisesRegex(ValueError, reason):
                verify(c, replace(p, work=corrupt))
        q = solve(example(0))
        q.blocked["c"] = "no placement within horizon"
        with self.assertRaisesRegex(ValueError, "hold reason"):
            verify(example(0), q)

    def test_concurrent_and_signed(self):
        c = pair()
        r = {"one": Person("work"), **{str(i): Person("work") for i in range(4)}}
        for kind, lag in [("SAME", 0), ("OVERLAP", 0), ("FS", -90)]:
            d = replace(
                c,
                slots=tuple(replace(s, roster=r) for s in c.slots),
                jobs=dict(c.jobs, a2=Job("A", parents=(Edge("a1", kind, lag),))),
            )
            p = solve(d)
            times = {b.key: b.start for b in p.work}
            self.assertEqual(times["a1"], times["a2"])
            verify(d, p)

    def test_station_bounds(self):
        c = pair()
        for j in [
            Job("B", earliest=c.slots[-1].start + 1),
            Job("B", latest=c.cutoff + 89),
        ]:
            d = replace(c, jobs=dict(c.jobs, b=j))
            self.assertIn("b", solve(d).blocked)
            with self.assertRaisesRegex(ValueError, "calendar"):
                verify(d, solve(c))

    def test_milestone_and_unknown_coverage(self):
        c = pair()
        for invalid in [
            Rule(((0, -1),), "release"),
            Rule(((0, 2), (0, 5)), "release"),
            Rule(((0, 3),), "unconfirmed"),
            Rule(((0, 1),), "release", 15),
        ]:
            with self.assertRaises(ValueError):
                solve(replace(c, rules={"A": invalid}))
        d = replace(c, rules={"A": c.rules["A"]})
        p = solve(d)
        self.assertIsNotNone(p.finish["B"])
        self.assertIsNone(p.penalties["B"])
        self.assertIsNone(p.total)
        d = replace(c, slots=c.slots[:1])
        p = solve(d)
        self.assertEqual(set(p.blocked), {"a1", "a2"})
        self.assertIsNone(p.finish["A"])
        self.assertIsNone(p.total)

    def test_boundary_and_withdrawal(self):
        t = datetime(2030, 1, 3, tzinfo=ZoneInfo("UTC"))
        h = [
            Event(t, 1, "A", "scheduled_date", "2030-01-03"),
            Event(t, 2, "A", "open_job", "root"),
            Event(t, 3, "A", "actual_unload", "done"),
            Event(t, 4, "A", "scheduled_date", ""),
        ]
        self.assertEqual(evaluate(h[:3], t, "UTC")[0].status, "in_scope")
        self.assertEqual(evaluate(h, t, "UTC")[0].status, "unknown_date")
        with self.assertRaisesRegex(ValueError, "timezone"):
            evaluate(h, t.replace(tzinfo=None), "UTC")

    def test_external_anchor(self):
        c = example(1)
        # External completion is evidence, absence from the eligible set is not.
        d = replace(
            c,
            rows=tuple(
                replace(r, open_jobs=(), status="no_open_work")
                if r.aircraft == "X"
                else r
                for r in c.rows
            ),
        )
        self.assertIn("waiting", solve(d).blocked)
        p = solve(replace(d, completed=dict(d.completed, x=(d.cutoff - 90, d.cutoff))))
        self.assertNotIn("waiting", p.blocked)
        self.assertNotIn("x", [b.key for b in p.work])

    def test_hold_and_demand(self):
        c = pair()
        p = solve(c)
        with self.assertRaisesRegex(ValueError, "hold"):
            verify(replace(c, jobs=dict(c.jobs, b=Job("B", hold=True))), p)
        with self.assertRaisesRegex(ValueError, "demand"):
            solve(replace(c, jobs=dict(c.jobs, b=Job("B", minutes=0))))

    def test_pair_exhaustive(self):
        from itertools import permutations

        c = pair()
        # One active person and one externally occupied window, no idle benefit.
        # Enumerate feasible slot assignments independently of the decoder.
        values = []
        for x, y, z in permutations([s.start for s in c.slots if not s.external], 3):
            if y < x + 90:
                continue
            values.append(
                10 * max(0, y + 90 - c.cutoff - 1440) + max(0, z + 90 - c.cutoff - 1440)
            )
        self.assertEqual(min(values), solve(c).total)

    def test_shared_tool_contention(self):
        c = pair()
        jobs = dict(c.jobs, a1=Job("A", tool="shared"), b=Job("B", tool="shared"))
        roster = {"one": Person("work"), "two": Person("work"), "three": Person("work")}

        def fixture(capacity):
            return replace(
                c,
                jobs=jobs,
                slots=tuple(
                    replace(s, roster=roster, tools={"shared": capacity})
                    for s in c.slots
                ),
            )

        constrained = solve(fixture(1))
        starts = {b.key: b.start for b in constrained.work}
        self.assertNotEqual(starts["a1"], starts["b"])
        with self.assertRaisesRegex(ValueError, "tool"):
            verify(fixture(1), solve(fixture(2)))

    def test_crew_and_capacity_boundaries(self):
        c = pair()
        for n in [0, 1, 2, 10]:
            roster = {str(i): Person("work") for i in range(n)}
            s = replace(c.slots[0], roster=roster)
            cap = 85 * n // 100
            good = replace(s, external=tuple((str(i), "outside") for i in range(cap)))
            d = replace(c, slots=(good,))
            self.assertFalse(solve(d).work)
            if cap < n:
                over = replace(good, external=good.external + ((str(cap), "outside"),))
                with self.assertRaisesRegex(ValueError, "external duty"):
                    solve(replace(c, slots=(over,)))
                with self.assertRaisesRegex(ValueError, "activation"):
                    verify(replace(c, slots=(over,)), solve(d))

    def test_rework_release(self):
        c = pair()
        child = replace(c.jobs["a1"], rework=True, parts=("missing",))
        d = replace(c, jobs=dict(c.jobs, a1=child))
        p = solve(d)
        self.assertEqual(
            p.blocked, {"a1": "parts", "a2": "unresolved dependency or cycle"}
        )
        released = replace(d, receipts=frozenset({"missing"}))
        q = solve(released)
        self.assertFalse(q.blocked)
        with self.assertRaisesRegex(ValueError, "parts"):
            verify(d, q)
