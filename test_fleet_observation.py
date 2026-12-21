"""Exercise the synthetic station variants with development data only."""

from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from audit_fleet import check_observations
from fleet_baseline import baseline
from fleet_cycle import paired_observations
from fleet_dispatch import Network
from fleet_intake import read
from fleet_source import CAL, ZONE, capture, structure, supplements
from model import admit
from refresh import Store
from verify import verify


def development(restricted):
    with TemporaryDirectory() as tmp:
        root = Path(tmp) / "source"

        def synthetic(seed):
            if seed != 107:
                raise ValueError("Development fixture only")
            return dict(supplements(seed), structure=structure(restricted=restricted))

        with patch("fleet_source.supplements", synthetic):
            checksum = capture(root, 9000, "development")
        return read(root, Store(CAL, zone=ZONE), "busy", checksum)


class ObservationTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = development(True)
        cls.case = cls.batch.case
        cls.plan = baseline(cls.case)
        cls.row = dict(
            inputs=cls.batch.report,
            observations=paired_observations(cls.case, cls.plan),
        )

    def test_calendar_staffing_and_active_pair_in_two_decoders(self):
        for restricted, suite in [(False, "challenge_c"), (True, "challenge_d")]:
            batch = self.batch if restricted else development(False)
            c = batch.case
            g = Network(c)
            for p in [
                self.plan if restricted else baseline(c),
                g.generate(g.dispatch_order()),
            ]:
                verify(c, p)
                row = dict(inputs=batch.report, observations=paired_observations(c, p))
                check_observations(suite, row, 2, c, p)
                self.assertEqual(len(row["observations"]), 2)
                self.assertEqual(
                    sorted(r["mode"] for r in row["observations"].values()),
                    ["OVERLAP", "SAME"],
                )
                if restricted:
                    self.assertTrue(
                        all(
                            b.start >= CAL.cutoff(3)
                            for b in p.work
                            if b.key.startswith("A15-")
                        )
                    )

    def test_missing_observation_blocks_acceptance_even_when_group_would_be_unknown(
        self,
    ):
        for parent, child in self.case.required_pairs:
            for key in [parent, child]:
                partial = replace(
                    self.plan,
                    work=[b for b in self.plan.work if b.key != key],
                    blocked={**self.plan.blocked, key: "no placement within horizon"},
                )
                with self.assertRaisesRegex(ValueError, "incomplete paired work"):
                    verify(self.case, partial)
                with self.assertRaisesRegex(ValueError, "missing required observation"):
                    paired_observations(self.case, partial)
            with self.assertRaisesRegex(ValueError, "invalid paired work"):
                admit(replace(self.case, required_pairs=((child, parent),)))

    def test_forged_crew_timing_and_receipt(self):
        for _, key in self.case.required_pairs:
            for corrupt in [dict(crew=("P000",)), dict(start=CAL.cutoff(2) + 31)]:
                invalid = replace(
                    self.plan,
                    work=[
                        replace(b, **corrupt) if b.key == key else b
                        for b in self.plan.work
                    ],
                )
                with self.assertRaises(ValueError):
                    verify(self.case, invalid)
                with self.assertRaises(ValueError):
                    check_observations("challenge_d", self.row, 2, self.case, invalid)
            for field, value in [
                ("witnessed_at", 0),
                ("until", 1),
                ("observer", "X"),
                ("mode", "FS"),
            ]:
                row = deepcopy(self.row)
                row["observations"][key][field] = value
                with self.assertRaises(ValueError):
                    check_observations("challenge_d", row, 2)

    def test_mandatory_cannot_replace_directed_rule_in_silence(self):
        with self.assertRaisesRegex(ValueError, "mandatory pairs"):
            check_observations(
                "challenge_d",
                self.row,
                2,
                replace(self.case, required_pairs=()),
                self.plan,
            )
        with self.assertRaisesRegex(ValueError, "staffing or station"):
            check_observations("challenge_c", self.row, 2)
        with self.assertRaisesRegex(ValueError, "duplicate paired work"):
            admit(replace(self.case, required_pairs=self.case.required_pairs * 2))
