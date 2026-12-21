"""Supplier exposure cannot override a cap or imply a fleet saving."""

from copy import deepcopy
from unittest import TestCase

from etrac import minute
from forward_risk import supplier_risk


class SupplierSensitivity(TestCase):
    def setUp(self):
        self.terms = dict(
            curve=((0, 1), (60, 10), (120, 2)),
            basis="original_744",
            day_offset=0,
            minute_of_day=0,
            lag=15,
        )
        self.row = dict(
            finishes={"A": minute("2031-01-24T01:30-05:00")},
            prices={"A": 360},
            inputs={"anchor": {"A": ["2031-01-24", "2031-01-25"]}},
        )
        self.part = dict(
            aircraft="A",
            ecd="2031-01-24T02:30-05:00",
            restricted=True,
            actual_arrival=None,
            capped=True,
            used_at="2031-01-23T06:00-05:00",
            scheduled="2031-01-23T06:15-05:00",
        )

    def test_uses_original_anchor_and_integrates_both_tiers(self):
        before = deepcopy((self.terms, self.row, self.part))
        check = supplier_risk(self.part, self.row, self.terms)
        self.assertEqual(check["booking_gap_minutes"], 20 * 60 + 15)
        self.assertEqual(check["minimum_slip_minutes"], 75)
        self.assertEqual(check["minimum_aircraft_penalty_increase"], 30 * 10 + 45 * 2)
        self.assertEqual((self.terms, self.row, self.part), before)

    def test_no_positive_claim_if_booking_has_room(self):
        p = self.part | dict(ecd="2031-01-24", scheduled="2031-01-24T00:15-05:00")
        check = supplier_risk(p, self.row, self.terms)
        self.assertEqual(check["booking_gap_minutes"], 0)
        self.assertEqual(check["minimum_aircraft_penalty_increase"], 0)
        self.assertEqual(check["supplier_at"], "2031-01-24T05:00+00:00")

    def test_unknown_price_or_time_is_never_free(self):
        for row in (
            self.row | dict(prices={"A": None}),
            self.row | dict(finishes={"A": None}, prices={"A": None}),
        ):
            check = supplier_risk(self.part, row, self.terms)
            self.assertIsNone(check["minimum_aircraft_penalty_increase"])
        with self.assertRaisesRegex(ValueError, "base price"):
            supplier_risk(self.part, self.row | dict(prices={"A": 400}), self.terms)

    def test_arrival_or_ordinary_ecd_has_no_cap_exposure(self):
        for p in (
            self.part | dict(capped=False),
            self.part | dict(restricted=False, actual_arrival="2031-01-23"),
        ):
            self.assertIsNone(supplier_risk(p, self.row, self.terms))
