#!/usr/bin/env python3
"""Regression tests for strict design-basis status classification."""
import copy, json, os, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import rts_engine

FIXTURE = os.path.join(ROOT, "examples", "test_fixture", "input_rts.json")

class DesignBasisStatusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(FIXTURE, encoding="utf-8") as f:
            cls.base = json.load(f)

    def test_historical_era5_never_becomes_final_from_text_references(self):
        inp = copy.deepcopy(self.base)
        inp["design"]["design_basis"] = {
            "weather_reference": "NOAA design conditions",
            "code_reference": "SBC 602 Table 5.2",
            "standard_reference": "ASHRAE Fundamentals Chapter 17",
            "weather_classification": "design_percentile",
            "solar_reference": "ERA5"
        }
        inp["design"]["weather_profile"] = {
            "weather_source": {
                "dataset": "ERA5 hourly reanalysis",
                "classification": "Weather-Based historical reanalysis; not ASHRAE percentile design weather"
            },
            "hourly": {
                "dry_bulb_c": [35.0] * 24,
                "beam_normal_w_m2": [0.0] * 24,
                "diffuse_horizontal_w_m2": [0.0] * 24
            }
        }
        self.assertEqual(rts_engine.compute(inp)["status"], "weather_based")

    def test_references_without_design_classification_do_not_make_final(self):
        inp = copy.deepcopy(self.base)
        inp["design"]["solar_series"] = [[0.0, 0.0] for _ in range(24)]
        inp["design"]["design_basis"] = {
            "weather_reference": "NOAA",
            "code_reference": "SBC 602",
            "standard_reference": "ASHRAE Fundamentals"
        }
        self.assertEqual(rts_engine.compute(inp)["status"], "preliminary")

    def test_final_requires_design_percentile_and_solar_basis(self):
        inp = copy.deepcopy(self.base)
        inp["design"]["solar_series"] = [[0.0, 0.0] for _ in range(24)]
        inp["design"]["design_basis"] = {
            "weather_reference": "NOAA 0.4% DB / mean coincident WB station design data",
            "code_reference": "SBC 602 Table 5.2",
            "standard_reference": "ASHRAE Fundamentals Chapter 17",
            "weather_classification": "design_percentile",
            "solar_reference": "Documented design-day solar series",
            "solar_classification": "measured_or_standard_design_series"
        }
        self.assertEqual(rts_engine.compute(inp)["status"], "final")

if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(DesignBasisStatusTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(0 if result.wasSuccessful() else 1)
