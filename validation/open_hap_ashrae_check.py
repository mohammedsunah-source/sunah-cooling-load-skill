#!/usr/bin/env python3
"""Open-source diagnostic comparison for SUNAH vs published HAP/ASHRAE 140 values.

This deliberately does NOT claim formal ASHRAE 140 compliance: SUNAH currently
runs a 24-hour design-day RTS model, while Standard 140 Case 600/900 reference
results are whole-year/weather-driven envelope tests. Results are diagnostic.
"""
import json, math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from bestest_case import case
import rts_engine as E

# Published Carrier HAP 6.2 / ASHRAE 140-2017 values, peak cooling kW.
# Ref bands are the range of reference programs reported in Carrier Table 1.
DATA = {
    "600": {"reference_min": 5.965, "reference_max": 6.827,
            "hap_official_forced": 8.027, "hap_manual_natural": 6.986},
    "900": {"reference_min": 2.888, "reference_max": 3.871,
            "hap_official_forced": 5.299, "hap_manual_natural": 3.949},
}
DAYS = [(196, "15-Jul"), (228, "16-Aug"), (255, "12-Sep")]

def run_day(mass, doy):
    inp = case(mass, doy)
    inp["design"]["shgc_angular"] = True
    result = E.compute(inp)
    # BESTEST infiltration: 0.5 ACH, room volume 48 m2 x 2.7 m.
    q_inf_per_k = 1.2 * 1006 * (0.5 * 48 * 2.7 / 3600)
    hourly = []
    for n, q in enumerate(result["building"]["hourly_total_kw"]):
        outdoor_db = inp["design"]["db"] - inp["design"]["range"] * E.RANGE_FRAC[n]
        hourly.append(q + q_inf_per_k * max(outdoor_db - inp["indoor"]["db"], 0) / 1000)
    peak = max(hourly)
    if not math.isfinite(peak) or peak < 0:
        raise AssertionError(f"Non-physical result: {mass=} {doy=} {peak=}")
    return peak, hourly.index(peak) + 1

def main():
    rows = []
    for mass, case_id in [("low", "600"), ("high", "900")]:
        values = []
        for doy, label in DAYS:
            peak, hour = run_day(mass, doy)
            values.append({"day": label, "doy": doy, "peak_kw": round(peak, 3), "peak_hour": hour})
        d = DATA[case_id]
        max_design = max(x["peak_kw"] for x in values)
        inside = d["reference_min"] <= max_design <= d["reference_max"]
        rows.append({"case": case_id, "days": values, "max_of_test_days_kw": max_design,
                     "ashrae140_reference_peak_kw": [d["reference_min"], d["reference_max"]],
                     "hap_6_2_official_forced_peak_kw": d["hap_official_forced"],
                     "hap_6_2_manual_natural_peak_kw": d["hap_manual_natural"],
                     "max_test_day_inside_reference_band": inside,
                     "scope_status": "NOT_EQUIVALENT_SCOPE"})
        print(f"Case {case_id}: " + ", ".join(f"{x['day']}={x['peak_kw']:.3f} kW@{x['peak_hour']}:00" for x in values))
        print(f"  max selected design day={max_design:.3f} kW; Std140 ref peak band={d['reference_min']:.3f}-{d['reference_max']:.3f} kW; "
              f"HAP 6.2 official forced={d['hap_official_forced']:.3f} kW; manually modified natural={d['hap_manual_natural']:.3f} kW")
        print(f"  Diagnostic band check: {'IN RANGE' if inside else 'OUTSIDE RANGE'} (not a formal pass/fail)")
    report = {"benchmark": "Carrier HAP 6.2 / ASHRAE 140-2017 public results",
              "engine": "SUNAH RTS design-day model, Hottel clear sky, angular SHGC assumed",
              "limitations": ["Selected design days are not the full Denver TMY3 annual run.",
                              "HAP's official forced-convection results are not directly comparable to the natural-convection reference band.",
                              "Carrier's manually modified natural-convection values are exploratory, not official HAP test results.",
                              "ASHRAE 140 is a method of test, not a universal pass/fail tolerance."],
              "results": rows}
    print(json.dumps(report, indent=2))
    print("BENCHMARK_DIAGNOSTIC_COMPLETED; no certification or equivalence claim.")
if __name__ == "__main__":
    main()
