#!/usr/bin/env python3
"""Adversarial regression tests for the SUNAH audit. Stdlib unittest; no project files are modified."""
import copy
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
import audit
import rts_engine

FIXTURE = os.path.join(ROOT, "examples", "test_fixture", "input_rts.json")


class AuditAdversarialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(FIXTURE, encoding="utf-8") as f:
            cls.base_input = json.load(f)
        cls.base_result = rts_engine.compute(cls.base_input)

    def findings(self, inp=None, result=None, report=None, extracted=None):
        return audit.run(
            copy.deepcopy(self.base_input if inp is None else inp),
            copy.deepcopy(self.base_result if result is None else result),
            copy.deepcopy(report),
            copy.deepcopy(extracted),
        )

    def codes(self, findings):
        return {item["code"] for item in findings}

    def test_valid_fixture_audit_does_not_crash(self):
        findings = self.findings()
        self.assertNotIn("AUDIT-INTERNAL", self.codes(findings))

    def test_zero_area_is_blocked_without_division_by_zero(self):
        inp = copy.deepcopy(self.base_input)
        inp["rooms"][0]["area_m2"] = 0
        codes = self.codes(self.findings(inp))
        self.assertIn("IN-AREA", codes)
        self.assertNotIn("AUDIT-INTERNAL", codes)

    def test_nan_area_is_blocked(self):
        inp = copy.deepcopy(self.base_input)
        inp["rooms"][0]["area_m2"] = float("nan")
        codes = self.codes(self.findings(inp))
        self.assertIn("IN-AREA", codes)
        self.assertNotIn("AUDIT-INTERNAL", codes)

    def test_missing_construction_with_code_limits_is_blocked_not_crashed(self):
        inp = copy.deepcopy(self.base_input)
        inp["code_limits"] = {"wall_u": 0.5}
        del inp["rooms"][0]["walls"][0]["construction"]
        codes = self.codes(self.findings(inp))
        self.assertIn("IN-SCHEMA", codes)
        self.assertNotIn("AUDIT-INTERNAL", codes)

    def test_negative_people_and_ventilation_are_blocked(self):
        inp = copy.deepcopy(self.base_input)
        inp["rooms"][0]["people"] = -2
        inp["ventilation"]["l_s_person"] = -3
        codes = self.codes(self.findings(inp))
        self.assertIn("IN-PEOPLE", codes)
        self.assertIn("IN-VENT-FLOW", codes)

    def test_missing_humidity_state_is_not_silently_inferred(self):
        inp = copy.deepcopy(self.base_input)
        inp["ventilation"]["conditions"][0].pop("wb", None)
        inp["ventilation"]["conditions"][0].pop("w_kg_kg", None)
        codes = self.codes(self.findings(inp))
        self.assertIn("IN-HUMIDITY", codes)

    def test_wet_bulb_above_dry_bulb_is_blocked(self):
        inp = copy.deepcopy(self.base_input)
        inp["ventilation"]["conditions"][0]["wb"] = inp["ventilation"]["conditions"][0]["db"] + 2
        codes = self.codes(self.findings(inp))
        self.assertIn("IN-WB", codes)

    def test_conflicting_code_limit_is_blocked(self):
        inp = copy.deepcopy(self.base_input)
        inp["code_limits"] = {"glass_u": 1.0}
        codes = self.codes(self.findings(inp))
        self.assertIn("CODE-U", codes)

    def test_false_final_report_with_assumed_core_input_is_blocked(self):
        report = {
            "meta": {"status": "final"},
            "values": [{"name": "Outdoor DB", "tag": "Assumed", "core": True, "source": "guess"}],
            "references": ["test reference"],
            "assumptions": ["test assumption"],
        }
        codes = self.codes(self.findings(report=report))
        self.assertIn("REP-FINAL", codes)

    def test_zero_stated_area_in_dxf_does_not_crash(self):
        extracted = {"room_labels": [{"stated_area_m2": 0}], "closed_polylines": [], "warnings": []}
        codes = self.codes(self.findings(extracted=extracted))
        self.assertNotIn("AUDIT-INTERNAL", codes)

    def test_result_sensible_latent_identity_is_checked(self):
        result = copy.deepcopy(self.base_result)
        result["building"]["total_kw"] += 5
        codes = self.codes(self.findings(result=result))
        self.assertIn("RES-SUM", codes)

    def test_audit_exception_fails_closed(self):
        # A deliberately malformed result must produce a blocking finding, never a clean audit.
        result = {"building": None, "rooms": None, "apartments": None, "floors": None}
        codes = self.codes(self.findings(result=result))
        self.assertTrue(codes.intersection({"RES-SCHEMA", "AUDIT-INTERNAL"}))


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(AuditAdversarialTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(0 if result.wasSuccessful() else 1)
