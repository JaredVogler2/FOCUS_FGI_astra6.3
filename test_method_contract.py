"""Read-only API clients must see each registered alternative exactly once."""

from importlib.util import find_spec
import unittest

from contracts import FLEET_METHODS, fleet_contracts
from fleet_search import METHODS
from audit_fleet import METHODS as EXPECTED


class MethodContract(unittest.TestCase):
    def test_registration(self):
        self.assertEqual(tuple(FLEET_METHODS), EXPECTED)
        self.assertEqual(EXPECTED, METHODS)
        schema = fleet_contracts()["economics"]["properties"]
        self.assertEqual(schema["method"]["enum"], FLEET_METHODS)
        alternatives = schema["aircraft"]["items"]["properties"]["alternatives"]
        self.assertEqual(alternatives["required"], FLEET_METHODS)
        roster = fleet_contracts()["economics/study"]["properties"]["methods"]
        self.assertEqual(roster["allOf"], schema["comparison"]["allOf"])
        self.assertEqual(roster["minItems"], len(METHODS))
        self.assertEqual(roster["minItems"], roster["maxItems"])

    @unittest.skipUnless(find_spec("jsonschema"), "Optional contract checker")
    def test_missing_or_repeated_comparator_is_invalid(self):
        from jsonschema import Draft202012Validator

        schema = fleet_contracts()["economics"]["properties"]["comparison"]
        check = Draft202012Validator(schema).is_valid
        valid = [
            dict(
                method=m,
                selected="baseline",
                penalty=None,
                subtotal=4500,
                priced=28,
                board_s=47.0,
                forecast_s=47.5,
            )
            for m in METHODS
        ]
        self.assertTrue(check(valid))
        self.assertTrue(check(valid[::-1]))
        for i, row in enumerate(valid):
            with self.subTest(name=row["method"]):
                missing = valid[:i] + valid[i + 1 :]
                self.assertFalse(check(missing))
                self.assertFalse(check(missing + [missing[0] | dict(board_s=48.5)]))
                self.assertFalse(check(missing + [row | dict(method="other")]))
