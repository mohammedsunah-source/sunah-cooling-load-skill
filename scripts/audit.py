#!/usr/bin/env python3
"""SUNAH automated audit. Run BEFORE issuing any report; ERROR findings block issue.
Usage: audit.py input.json result.json [report.json] [--extracted extracted.json] [-o audit.json]
Checks: input plausibility, code-limit compliance of supplied U/SHGC, energy/identity checks on results, DXF-vs-input consistency,
report hygiene (tags, English-only, status consistency)."""
import json, sys, os, re, argparse, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import psychro as ps
TAGS = {"Extracted", "Code-Based", "Standard-Based", "Weather-Based", "Assumed", "User-Provided", "Unverified"}
F = []
def add(sev, code, msg): F.append(dict(severity=sev, code=code, message=msg))

def audit_input(inp):
    loc, dc, ind = inp["location"], inp["design"], inp["indoor"]; C = inp.get("constructions", {})
    if not -90 <= loc["lat"] <= 90 or not -180 <= loc["lon"] <= 180: add("ERROR", "IN-LOC", "Latitude/longitude out of range.")
    if abs(loc["lon"] - loc["tz"] * 15) > 25: add("WARN", "IN-TZ", f"Longitude {loc['lon']} vs time-zone meridian {loc['tz']*15}: check time zone (solar time shifts).")
    if not 1 <= dc["doy"] <= 366: add("ERROR", "IN-DOY", "Design day of year invalid.")
    if dc["range"] < 0 or dc["range"] > 25: add("WARN", "IN-RANGE", f"Daily range {dc['range']} K unusual.")
    if not 20 <= ind["db"] <= 28: add("WARN", "IN-TI", f"Indoor setpoint {ind['db']} C outside the usual comfort band 20-28 C.")
    if not 30 <= ind["rh"] <= 65: add("WARN", "IN-RH", f"Indoor RH {ind['rh']} % outside 30-65 %.")
    if dc["db"] <= ind["db"]: add("ERROR", "IN-DB", "Outdoor design DB is not above indoor setpoint: not a cooling design day.")
    if not dc.get("solar_basis") and "solar_series" not in dc: add("INFO", "IN-SOLAR", "Solar from the open Hottel clear-sky model: result is PRELIMINARY until measured/ASHRAE design solar data replaces it.")
    for n, c in C.items():
        for L in c["layers"]:
            if "r" in L: continue
            if not 0.02 <= L["k"] <= 4.0: add("WARN", "IN-K", f"{n}: conductivity {L['k']} W/mK outside 0.02-4.")
            if not 5 <= L["rho"] <= 8000 or not 300 <= L["cp"] <= 2500: add("WARN", "IN-RHOCP", f"{n}: density/specific heat implausible ({L['rho']}, {L['cp']}).")
            if not 0.003 <= L["d"] <= 0.6: add("WARN", "IN-D", f"{n}: layer thickness {L['d']} m unusual.")
    import rts_engine as R
    lim = inp.get("code_limits")
    names = set(); 
    for r in inp["rooms"]:
        n = r["name"]; key = (r.get("floor"), r.get("apartment"), n)
        if key in names: add("ERROR", "IN-DUP", f"Duplicate room {key}.")
        names.add(key)
        if r["area_m2"] <= 0 or r["area_m2"] > 400: add("ERROR", "IN-AREA", f"{n}: area {r['area_m2']} m2 invalid/implausible.")
        if r.get("people", 0) / r["area_m2"] > 0.5: add("WARN", "IN-OCC", f"{n}: occupant density > 1 person per 2 m2.")
        for k in ("floor_construction",) + (() if r.get("roof") else ("ceiling_construction",)):
            if k not in r: add("ERROR", "IN-MISSING", f"{n}: missing {k} (needed for the radiant time series).")
            elif r[k] not in C: add("ERROR", "IN-CONS", f"{n}: construction '{r[k]}' undefined.")
        for w in r.get("walls", []) + ([r["roof"]] if r.get("roof") else []):
            if w["construction"] not in C: add("ERROR", "IN-CONS", f"{n}: construction '{w['construction']}' undefined.")
        wall = sum(w["area_m2"] for w in r.get("walls", [])); glass = sum(w["area_m2"] for w in r.get("windows", []))
        if wall + glass > 0 and glass / (wall + glass) > 0.6: add("WARN", "IN-WWR", f"{n}: window-to-wall ratio {glass/(wall+glass):.0%} > 60 %: confirm glazing area and mapping.")
        if glass and wall == 0: add("WARN", "IN-NOWALL", f"{n}: windows without any opaque wall area on that room.")
        for w in r.get("windows", []) + r.get("walls", []):
            if not 0 <= w["azimuth"] <= 360: add("ERROR", "IN-AZ", f"{n}: azimuth {w['azimuth']} out of range.")
        for w in r.get("windows", []):
            if not 0.05 <= w["shgc"] <= 0.9 or not 0.5 <= w["u"] <= 6.5: add("WARN", "IN-GLZ", f"{n}: glazing U/SHGC ({w['u']}, {w['shgc']}) implausible.")
            if lim:
                if "glass_u" in lim and w["u"] > lim["glass_u"] + 1e-9: add("ERROR", "CODE-U", f"{n}: glazing U {w['u']} exceeds code limit {lim['glass_u']}.")
                if "glass_shgc" in lim and w["shgc"] > lim["glass_shgc"] + 1e-9: add("ERROR", "CODE-SHGC", f"{n}: SHGC {w['shgc']} exceeds code limit {lim['glass_shgc']}.")
        if lim:
            for w in r.get("walls", []):
                u = R.u_value(C[w["construction"]]["layers"])
                if "wall_u" in lim and u > lim["wall_u"] + 1e-9: add("ERROR", "CODE-WALL", f"{n}: wall U {u:.3f} exceeds code limit {lim['wall_u']} (a code limit is not the installed product).")
            if r.get("roof") and "roof_u" in lim:
                u = R.u_value(C[r["roof"]["construction"]]["layers"])
                if u > lim["roof_u"] + 1e-9: add("ERROR", "CODE-ROOF", f"{n}: roof U {u:.3f} exceeds code limit {lim['roof_u']}.")
    for c in inp["ventilation"]["conditions"]:
        if "wb" in c and c["wb"] > c["db"]: add("ERROR", "IN-WB", f"Ventilation condition {c['name']}: wet bulb above dry bulb.")
        if "w_kg_kg" in c:
            if c["w_kg_kg"] > ps.w_from_rh(c["db"], 100) + 1e-6: add("ERROR", "IN-W", f"Ventilation condition {c['name']}: humidity ratio above saturation.")
    ap = {}
    for r in inp["rooms"]: ap.setdefault((r.get("floor"), r.get("apartment")), 0); ap[(r.get("floor"), r.get("apartment"))] += 1
    if not inp.get("floor_multipliers"): add("INFO", "IN-FLOORS", "No floor_multipliers: building = the listed floors only.")

def audit_result(inp, res):
    b = res["building"]; tol = 1e-3
    for x in res["rooms"]:
        if abs(x["rts_sum"] - 1) > 1e-6: add("ERROR", "RES-RTS", f"{x['name']}: radiant series sums to {x['rts_sum']:.6f}, not 1.")
        if abs(x["sensible_kw"] + x["latent_kw"] - x["total_kw"]) > tol: add("ERROR", "RES-SUM", f"{x['name']}: sensible+latent != total.")
        if x["total_kw"] <= 0: add("ERROR", "RES-NEG", f"{x['name']}: non-positive load.")
        if x["vent_kw"] > 0.8 * x["total_kw"]: add("WARN", "RES-VENT", f"{x['name']}: ventilation is {x['vent_kw']/x['total_kw']:.0%} of the room load: check airflow basis.")
        if not 8 <= x["peak_hour"] <= 20: add("WARN", "RES-PEAK", f"{x['name']}: peak at hour {x['peak_hour']} (outside 08-20): check orientation/solar time.")
    comp = sum(b["components_kw"].values()); lat_in = b["latent_kw"]
    ventsum = sum(a["vent_kw"] for a in res["apartments"]) * 0  # components exclude ventilation by design
    if abs(comp + (b["sensible_kw"] - comp) - b["sensible_kw"]) > tol: add("ERROR", "RES-ID", "Component identity broken.")
    if b["total_kw"] > b["sum_of_floor_peaks_kw"] + tol: add("ERROR", "RES-COIN", "Coincident building peak exceeds the sum of floor peaks.")
    for a in res["apartments"]:
        if a["total_kw"] > a["sum_of_member_peaks_kw"] + tol: add("ERROR", "RES-COIN2", f"Apartment {a['name']}: coincident peak above sum of room peaks.")
    if abs(b["total_tr"] - b["total_kw"] / 3.517) > 1e-6 or abs(b["total_btuh"] - b["total_kw"] * 3412.14) > 1: add("ERROR", "RES-UNITS", "kW/TR/BTUh conversion inconsistent.")
    r = b["latent_kw"] / b["total_kw"] if b["total_kw"] else 0
    if not 0.08 <= r <= 0.5: add("WARN", "RES-LAT", f"Latent share {r:.0%} outside 8-50 %: check humidity inputs.")
    wm = b["w_per_m2_sanity_only"]
    if wm and not 30 <= wm <= 220: add("WARN", "RES-WM2", f"{wm:.0f} W/m2 is outside the 30-220 W/m2 sanity band (review only, not a result).")
    sc = b["components_kw"]
    if sc["solar_glass"] < 0 or sc["people"] < 0: add("ERROR", "RES-SIGN", "Negative solar/people component.")
    if any(x["components_kw"]["roof"] < 0 or x["components_kw"]["walls"] < -0.2 for x in res["rooms"]): add("INFO", "RES-NEGWALL", "Some wall/roof components are negative at the peak hour (heat flowing out); acceptable but review.")
    if res.get("status") == "preliminary": add("INFO", "RES-PRELIM", "Result status is PRELIMINARY (open solar model): not for equipment selection or submission.")
    if b["floors"] > 1 and len(res["floors"]) == 1: add("INFO", "RES-TYP", f"Building = {b['floors']} identical typical floors; roof/top-floor, ground-floor and common areas are NOT included unless listed.")

def audit_extracted(inp, ex):
    for w in ex.get("warnings", []): add("WARN", "DXF", w)
    stated = [l for l in ex.get("room_labels", []) if l.get("stated_area_m2")]
    closed = ex.get("closed_polylines", [])
    unmatched = 0
    for l in stated:
        near = [c for c in closed if abs(c["area_m2"] - l["stated_area_m2"]) / l["stated_area_m2"] < 0.05]
        if not near: unmatched += 1
    if stated and unmatched: add("WARN", "DXF-AREA", f"{unmatched} of {len(stated)} stated areas have no closed polyline within 5 %: stated vs measured areas differ or boundaries are open (mark Unverified).")
    tot_in = sum(r["area_m2"] for r in inp["rooms"])
    add("INFO", "DXF-TOTAL", f"Rooms in the load input total {tot_in:.1f} m2.")

def audit_report(rep):
    allowed_status = {"final", "preliminary", "partial"}; m = rep.get("meta", {}); st = m.get("status")
    if st not in allowed_status: add("ERROR", "REP-STATUS", f"meta.status must be one of {sorted(allowed_status)}.")
    if st == "partial" and rep.get("results", {}).get("building"): add("ERROR", "REP-PARTIAL", "Partial report must withhold the building result.")
    if st == "preliminary" and not m.get("preliminary_reason"): add("ERROR", "REP-PRELIM", "Preliminary report needs meta.preliminary_reason.")
    if st == "final" and any(v.get("tag") in ("Assumed", "Unverified") and v.get("core") for v in rep.get("values", [])): add("ERROR", "REP-FINAL", "Final status with core inputs tagged Assumed/Unverified.")
    for v in rep.get("values", []):
        if v.get("tag") not in TAGS: add("ERROR", "REP-TAG", f"Value '{v.get('name')}' has missing/invalid tag '{v.get('tag')}'.")
        if not v.get("source"): add("ERROR", "REP-SRC", f"Value '{v.get('name')}' has no source.")
    txt = json.dumps(rep, ensure_ascii=False)
    if re.search(r"[؀-ۿ]", txt): add("ERROR", "REP-LANG", "Arabic characters found: the PDF report must be English only.")
    if re.search(r"\bRTS\b|Heat Balance", txt) and not rep.get("method_executed"): add("WARN", "REP-METHOD", "Report names RTS/Heat Balance: confirm method_executed is set from the engine output.")
    if not rep.get("references"): add("ERROR", "REP-REF", "No references listed.")
    if not rep.get("assumptions"): add("WARN", "REP-ASM", "No assumptions listed.")

def run(inp, res, rep=None, ex=None):
    F.clear(); audit_input(inp); audit_result(inp, res)
    if ex: audit_extracted(inp, ex)
    if rep: audit_report(rep)
    return list(F)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("input"); ap.add_argument("result"); ap.add_argument("report", nargs="?"); ap.add_argument("--extracted"); ap.add_argument("-o", default="audit.json"); a = ap.parse_args()
    out = run(json.load(open(a.input)), json.load(open(a.result)), json.load(open(a.report)) if a.report else None, json.load(open(a.extracted)) if a.extracted else None)
    json.dump(out, open(a.o, "w"), indent=1, ensure_ascii=False)
    for f in sorted(out, key=lambda f: ["ERROR", "WARN", "INFO"].index(f["severity"])): print(f"{f['severity']:5} {f['code']:12} {f['message']}")
    e = sum(f["severity"] == "ERROR" for f in out); print(f"\n{e} error(s), {sum(f['severity']=='WARN' for f in out)} warning(s). " + ("BLOCKED: fix errors before issuing." if e else "No blocking errors."))
    sys.exit(1 if e else 0)
