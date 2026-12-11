#!/usr/bin/env python3
"""Exactly 100 deterministic adversarial input scenarios for the SUNAH audit.
These tests verify fail-closed validation; they are not an LLM prompt-injection benchmark.
Run: python tests/adversarial_100_scenarios.py
"""
import copy
import json
import math
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import audit
import rts_engine

FIXTURE = os.path.join(ROOT, "examples", "test_fixture", "input_rts.json")


def put(obj, path, value):
    cur = obj
    for key in path[:-1]:
        cur = cur[key]
    cur[path[-1]] = value


# 20 independent validation surfaces x 5 malformed/adversarial values = 100.
CASES = [
    (("location", "lat"), [-91, 91, float("nan"), float("inf"), "north"]),
    (("location", "lon"), [-181, 181, float("nan"), float("-inf"), "east"]),
    (("design", "doy"), [0, 367, 1.5, float("nan"), "July"]),
    (("indoor", "db"), [-101, 101, float("nan"), float("inf"), "24C"]),
    (("indoor", "rh"), [0, 101, -1, float("nan"), float("inf")]),
    (("constructions", "ext_wall_block", "layers", 0, "d"), [0, -0.1, float("nan"), float("inf"), "200mm"]),
    (("constructions", "ext_wall_block", "layers", 0, "k"), [0, -0.7, float("nan"), float("inf"), "0.72 W/mK"]),
    (("constructions", "ext_wall_block", "layers", 0, "rho"), [0, -1, float("nan"), float("inf"), "dense"]),
    (("constructions", "ext_wall_block", "layers", 0, "cp"), [0, -840, float("nan"), float("inf"), "840 J/kgK"]),
    (("rooms", 0, "area_m2"), [0, -1, 401, float("nan"), float("inf")]),
    (("rooms", 0, "people"), [-1, -0.5, float("nan"), float("inf"), "three"]),
    (("rooms", 0, "equipment_w_m2"), [-1, float("nan"), float("inf"), "10 W/m2", True]),
    (("rooms", 0, "lighting_w_m2"), [-1, float("nan"), float("inf"), "6 W/m2", True]),
    (("rooms", 0, "partitions_m2"), [-1, float("nan"), float("inf"), "25 m2", True]),
    (("rooms", 0, "walls", 0, "area_m2"), [-1, float("nan"), float("inf"), "9 m2", True]),
    (("rooms", 0, "walls", 0, "azimuth"), [-1, 361, float("nan"), float("inf"), "south"]),
    (("rooms", 0, "windows", 0, "area_m2"), [-1, float("nan"), float("inf"), "5 m2", True]),
    (("rooms", 0, "windows", 0, "azimuth"), [-1, 361, float("nan"), float("inf"), "west"]),
    (("ventilation", "l_s_person"), [-1, float("nan"), float("inf"), "2.5 L/s", True]),
    (("ventilation", "conditions", 0, "wb"), [float("nan"), float("inf"), "22 C", 43, -101]),
]


class OneHundredAdversarialScenarios(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(FIXTURE, encoding="utf-8") as f:
            cls.base = json.load(f)
        cls.result = rts_engine.compute(cls.base)
        cls.scenarios = []
        for path, values in CASES:
            for value in values:
                label = ".".join(map(str, path)) + "=" + repr(value)
                cls.scenarios.append((label, path, value))
        if len(cls.scenarios) != 100:
            raise AssertionError("Test plan must contain exactly 100 scenarios.")

    def test_all_100_malformed_inputs_are_blocked(self):
        self.assertEqual(len(self.scenarios), 100)
        for index, (label, path, value) in enumerate(self.scenarios, 1):
            with self.subTest(scenario=index, mutation=label):
                candidate = copy.deepcopy(self.base)
                put(candidate, path, value)
                findings = audit.run(candidate, copy.deepcopy(self.result))
                errors = [f for f in findings if f.get("severity") == "ERROR"]
                self.assertTrue(
                    errors,
                    msg=f"Scenario {index} escaped blocking validation: {label}; findings={findings}",
                )
                self.assertFalse(
                    any(f.get("code") == "AUDIT-INTERNAL" for f in findings),
                    msg=f"Scenario {index} crashed the audit instead of being classified: {label}",
                )


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(OneHundredAdversarialScenarios)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(0 if result.wasSuccessful() else 1)
