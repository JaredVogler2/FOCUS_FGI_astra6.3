"""Compare the sparse slack algorithm with independent complete-plan checks."""

from dataclasses import replace
from itertools import permutations
import unittest

from fleet_oracle import candidate
from fleet_slack import margins, verify_margin
from model import Booking, Edge
from test_fleet_crew import example
from verify import verify


def exhaustive_delay(c, p, key):
    original = next(b for b in p.work if b.key == key)
    rest = [b for b in p.work if b.key != key]
    for s in reversed(c.slots):
        if s.start <= original.start:
            return 0
        for crew in permutations(s.roster, len(original.crew)):
            shifted = candidate(c, [*rest, Booking(key, s.start, crew)], p.blocked)
            try:
                verify(c, shifted)
            except ValueError:
                continue
            if shifted.finish == p.finish and shifted.penalties == p.penalties:
                return s.start - original.start
    return 0


class CounterfactualTests(unittest.TestCase):
    def confirm(self, c, p):
        verify(c, p)
        for key, m in margins(c, p).items():
            self.assertEqual(m.minutes, exhaustive_delay(c, p, key))
            if m.minutes:
                self.assertTrue(verify_margin(c, p, key, m))

    def test_all_endpoint_rules(self):
        c, p = example()
        for kind, lag in [
            ("FS", 0),
            ("SS", 120),
            ("FF", 100),
            ("SF", 150),
            ("AFTER", 0),
            ("FS", -140),
        ]:
            j = replace(c.jobs["A-close"], parents=(Edge("A-prep", kind, lag),))
            self.confirm(replace(c, jobs={**c.jobs, "A-close": j}), p)
        for kind in ("SAME", "OVERLAP"):
            j = replace(c.jobs["B"], parents=(Edge("A-prep", kind),))
            self.confirm(replace(c, jobs={**c.jobs, "B": j}), p)

    def test_transfer_and_personal_budgets(self):
        c, p = example()
        for budget in [120, 135, 200]:
            roster = {
                n: replace(person, budget=budget)
                for n, person in c.slots[0].roster.items()
            }
            case = replace(c, slots=tuple(replace(s, roster=roster) for s in c.slots))
            self.confirm(case, p)
        self.confirm(replace(c, locks=(p.work[0],)), p)
        slots = list(c.slots)
        slots[1] = replace(slots[1], external=(("High", "outside"),))
        slots[2] = replace(slots[2], external=(("Mid", "A"), ("Other", "B")))
        case = replace(c, slots=tuple(slots))
        self.confirm(case, p)
        # The worker returning from an outside, whole-window duty lacks
        # transfer room to take the only later free seat at the third slot.
        self.assertEqual(margins(case, p)["A-prep"].minutes, 75)

    def test_dedicated_mentor_and_withdrawn_certificates(self):
        c, p = example(mentor=True)
        self.confirm(c, p)
        for index in (0, 1):
            roster = dict(c.slots[0].roster)
            person = roster[("Coach", "Backup")[index]]
            roster[("Coach", "Backup")[index]] = replace(
                person, valid_until=c.slots[1].end
            )
            d = replace(c, slots=tuple(replace(s, roster=roster) for s in c.slots))
            self.confirm(d, p)
