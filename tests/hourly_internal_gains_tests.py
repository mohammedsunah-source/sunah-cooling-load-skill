#!/usr/bin/env python3
"""Regression tests for hourly, source-resolved internal gains in the RTS engine."""
import copy
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from rts_engine import compute, internal_gain_profiles


class HourlyInternalGainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(ROOT, "examples", "test_fixture", "input_rts.json"), encoding="utf-8") as f:
            cls.fixture = json.load(f)

    def configured(self):
        inp = copy.deepcopy(self.fixture)
        room = inp["rooms"][0]
        room["equipment_w_m2"] = 0
        room["internal_gains"] = {
            "people": {"count": 2, "schedule": [0] * 8 + [1] * 10 + [0] * 6,
                       "sensible_w_per_person": 72, "latent_w_per_person": 45},
            "lighting": {"installed_w": 600, "schedule": [0] * 8 + [1] * 10 + [0] * 6,
                         "radiant_fraction": 0.6},
            "equipment": [{"name": "Office equipment", "input_w": 1000, "quantity": 1,
                           "schedule": [0] * 8 + [1] * 10 + [0] * 6,
                           "heat_to_zone_fraction": 0.8, "sensible_fraction": 0.75,
                           "radiant_fraction": 0.3}]
        }
        return inp

    def test_profiles_respect_hourly_schedules_and_heat_fractions(self):
        inp = self.configured()
        room = inp["rooms"][0]
        fr = {"people": 0.7, "lighting": 0.67, "equipment": 0.3}
        p = internal_gain_profiles(room, inp["gains"], fr)
        self.assertEqual(p["people_sensible"][0], 0)
        self.assertEqual(p["people_sensible"][9], 144)
        self.assertEqual(p["people_latent"][9], 90)
        self.assertEqual(p["lighting"][9], 600)
        self.assertEqual(p["equipment_sensible"][9], 600)
        self.assertAlmostEqual(p["equipment_latent"][9], 200)
        self.assertEqual(p["equipment_sensible"][0], 0)

    def test_engine_uses_hourly_latent_and_reports_source_breakdown(self):
        result = compute(self.configured())
        room = next(x for x in result["rooms"] if x["name"] == "Living")
        self.assertIn("internal_gains_peak_w", room)
        self.assertGreater(room["internal_gains_peak_w"]["people_latent"], 0)
        self.assertGreater(room["internal_gains_peak_w"]["equipment_latent"], 0)
        self.assertEqual(len(result["building"]["hourly_total_kw"]), 24)
        self.assertGreater(result["building"]["total_kw"], 0)
        self.assertAlmostEqual(result["building"]["sensible_kw"] + result["building"]["latent_kw"],
                               result["building"]["total_kw"], places=6)

    def test_aggregate_residential_sensible_and_latent_profiles_enter_rts(self):
        inp = self.configured()
        room = inp["rooms"][0]
        room["people"] = 0
        room["internal_gains"] = {
            "aggregate_residential": {
                "sensible_w": 500, "latent_w": 120,
                "schedule": [0.0] * 15 + [1.0] + [0.0] * 8,
                "radiant_fraction": 0.30
            }
        }
        fr = {"people": 0.7, "lighting": 0.67, "equipment": 0.3}
        profiles = internal_gain_profiles(room, inp["gains"], fr)
        self.assertEqual(profiles["aggregate_sensible"][15], 500)
        self.assertEqual(profiles["aggregate_latent"][15], 120)
        self.assertEqual(profiles["internal_latent"][15], 120)
        self.assertEqual(profiles["aggregate_sensible"][14], 0)
        result = compute(inp)
        out = next(x for x in result["rooms"] if x["name"] == "Living")
        self.assertEqual(out["internal_gains_hourly_w"]["aggregate_residential_sensible"][15], 500)
        self.assertEqual(out["internal_gains_hourly_w"]["aggregate_residential_latent"][15], 120)

    def test_aggregate_profile_requires_24_hour_schedule(self):
        inp = self.configured()
        inp["rooms"][0]["internal_gains"] = {"aggregate_residential": {
            "sensible_w": 300, "latent_w": 80, "schedule": [1, 0],
            "radiant_fraction": 0.3
        }}
        with self.assertRaisesRegex(ValueError, "exactly 24"):
            compute(inp)

    def test_bad_schedule_length_is_rejected(self):
        inp = self.configured()
        inp["rooms"][0]["internal_gains"]["lighting"]["schedule"] = [1, 0]
        with self.assertRaisesRegex(ValueError, "exactly 24"):
            compute(inp)

    def test_bad_equipment_fraction_is_rejected(self):
        inp = self.configured()
        inp["rooms"][0]["internal_gains"]["equipment"][0]["heat_to_zone_fraction"] = 1.2
        with self.assertRaisesRegex(ValueError, "must be 0..1"):
            compute(inp)

    def test_missing_equipment_heat_fraction_is_rejected(self):
        inp = self.configured()
        del inp["rooms"][0]["internal_gains"]["equipment"][0]["heat_to_zone_fraction"]
        with self.assertRaisesRegex(ValueError, "is required"):
            compute(inp)

    def test_legacy_constant_inputs_remain_supported(self):
        result = compute(copy.deepcopy(self.fixture))
        self.assertGreater(result["building"]["total_kw"], 0)
        self.assertIn("internal_gains_peak_w", result["rooms"][0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
