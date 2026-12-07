#!/usr/bin/env python3
"""Internal-consistency tests for the SUNAH engines. Run before trusting a study: python scripts/selftest.py
These prove conservation and limiting-case behaviour. They are NOT a benchmark against ASHRAE 140 / commercial software."""
import json, math, os, sys, cmath
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rts_engine as R, psychro as P
fx = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "examples", "test_fixture", "input_rts.json")
fails = []
def check(name, ok, info=""):
    print(("PASS " if ok else "FAIL ") + name + (" | " + str(info) if info else "")); 
    if not ok: fails.append(name)
check("psychrometric self-check", os.system(f"{sys.executable} {os.path.dirname(__file__) or '.'}/psychro.py > /dev/null") == 0)
heavy = [{"d": 0.2, "k": 1.4, "rho": 2300, "cp": 880}]; light = [{"d": 0.02, "k": 0.16, "rho": 600, "cp": 1200}]
for nm, lay in (("heavy", heavy), ("light", light)):
    u = R.u_value(lay); check(f"{nm} wall: 1/B(k=0) equals steady U", abs(R.wall_response(lay, 0) - u) < 1e-9, round(u, 4))
a_h = abs(R.wall_response(heavy, 1)); a_l = abs(R.wall_response(light, 1)); u_h = R.u_value(heavy)
check("heavy wall damps the daily swing (|Y(1)| < U)", a_h < u_h * 0.8, f"{a_h:.3f} vs {u_h:.3f}")
check("heavy wall has a positive time lag", -cmath.phase(R.wall_response(heavy, 1)) / (2 * math.pi) * 24 > 1.0, f"{-cmath.phase(R.wall_response(heavy,1))/(2*math.pi)*24:.2f} h")
# steady-periodic energy conservation: mean load == mean gain for every component and room
inp = json.load(open(fx)); res = R.compute(inp)
for x in res["rooms"]:
    check(f"{x['name']}: radiant series sums to 1", abs(x["rts_sum"] - 1) < 1e-9, x["rts_sum"])
# constant gain => constant load
rad = R.radiant_series(inp["rooms"][0], inp["constructions"])[0]; X = [100.0] * 24
Y = R.apply(X, {k: rad[k] for k in range(24)}); check("constant radiant gain -> equal constant load", max(abs(v - 100) for v in Y) < 1e-6)
# all gains zero except lighting: load mean equals gain mean
r0 = R.compute(inp); 
import copy; i2 = copy.deepcopy(inp)
for r in i2["rooms"]: r["windows"] = []; r["walls"] = []; r["equipment_w_m2"] = 0; r["people"] = 0
i2["gains"]["lighting_w_m2"] = 6; res2 = R.compute(i2)
exp = sum(r["area_m2"] for r in i2["rooms"]) * 6 / 1000
check("lighting-only: mean load equals mean gain (energy conservation)", abs(sum(res2["building"]["hourly_total_kw"]) / 24 - exp - sum(a["vent_kw"] for a in res2["apartments"])) < 2e-3, f"{sum(res2['building']['hourly_total_kw'])/24:.3f}")
check("coincident building peak <= sum of floor peaks", res["building"]["total_kw"] <= res["building"]["sum_of_floor_peaks_kw"] + 1e-9)
check("apartment coincident <= sum of room peaks", all(a["total_kw"] <= a["sum_of_member_peaks_kw"] + 1e-9 for a in res["apartments"]))
print("\nALL PASS" if not fails else "\nFAILED: " + ", ".join(fails)); sys.exit(1 if fails else 0)
