#!/usr/bin/env python3
"""Tests for scope-checked SBC/ASHRAE default resolution."""
import copy, json, os, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import standards_resolver as SR
import rts_engine as RTS

FIXTURE = os.path.join(ROOT, "examples", "test_fixture", "input_rts.json")

class StandardsResolverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(FIXTURE, encoding="utf-8") as f:
            cls.base = json.load(f)

    def configured(self):
        x = copy.deepcopy(self.base)
        x["design"]["standard_defaults"] = {
            "building_type": "residential_low_rise",
            "climate_zone": 1,
            "conditioned_envelope": True,
            "glazing_to_gross_wall_percent": 20,
            "construction_roles": {"roof": "roof_c", "mass_wall": "ext_wall_block"},
            "ventilation_basis": "ASHRAE_62.2_2022_4_1b",
            "bedroom_count": 2
        }
        x["rooms"][0]["room_type"] = "living"
        x["rooms"][1]["room_type"] = "bedroom"
        x["rooms"][2]["room_type"] = "bedroom"
        for room in x["rooms"]:
            room.pop("people", None)
            for w in room.get("windows", []):
                w.pop("u", None); w.pop("shgc", None)
        return x

    def test_envelope_defaults_meet_or_exceed_code_targets(self):
        x, manifest = SR.resolve(self.configured())
        self.assertLessEqual(RTS.u_value(x["constructions"]["roof_c"]["layers"]), 0.2720001)
        self.assertLessEqual(RTS.u_value(x["constructions"]["ext_wall_block"]["layers"]), 0.4030001)
        self.assertTrue(any(a["name"].startswith("SBC 602") for a in manifest["applied"]))

    def test_glazing_defaults_are_selected_by_window_ratio(self):
        x, _ = SR.resolve(self.configured())
        for room in x["rooms"]:
            for w in room.get("windows", []):
                self.assertEqual(w["u"], 2.668)
                self.assertEqual(w["shgc"], 0.25)

    def test_occupancy_and_ventilation_are_resolved_and_registered(self):
        x, _ = SR.resolve(self.configured())
        self.assertEqual([r["people"] for r in x["rooms"]], [1, 1, 1])
        area = sum(r["area_m2"] for r in x["rooms"])
        expected = 0.15 * area + 3.5 * 3
        self.assertAlmostEqual(x["ventilation"]["l_s_m2"] * area, expected, places=6)
        self.assertEqual(x["ventilation"]["l_s_person"], 0.0)
        self.assertTrue(any(r["tag"] == "Code-Based" for r in x["register"]))
        self.assertTrue(any(r["tag"] == "Standard-Based" for r in x["register"]))

    def test_unsupported_climate_zone_fails_closed(self):
        x = self.configured()
        x["design"]["standard_defaults"]["climate_zone"] = 2
        with self.assertRaises(ValueError):
            SR.resolve(x)

    def test_unknown_building_type_fails_closed(self):
        x = self.configured()
        x["design"]["standard_defaults"]["building_type"] = "office"
        with self.assertRaises(ValueError):
            SR.resolve(x)

    def test_missing_construction_role_fails_closed(self):
        x = self.configured()
        x["design"]["standard_defaults"]["construction_roles"].pop("roof")
        with self.assertRaises(ValueError):
            SR.resolve(x)

    def test_no_scope_declaration_does_not_guess(self):
        x = copy.deepcopy(self.base)
        y, manifest = SR.resolve(x)
        self.assertEqual(y, x)
        self.assertEqual(manifest["applied"], [])
        self.assertTrue(manifest["unresolved"])

if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(StandardsResolverTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(0 if result.wasSuccessful() else 1)
