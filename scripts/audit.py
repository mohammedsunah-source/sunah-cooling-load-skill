#!/usr/bin/env python3
"""Defensive SUNAH audit. ERROR findings block report issue; malformed inputs must never crash the audit."""
import json, sys, os, re, argparse, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import psychro as ps

TAGS = {"Extracted", "Code-Based", "Standard-Based", "Weather-Based", "Assumed", "User-Provided", "Unverified"}
F = []

def add(sev, code, msg):
    F.append(dict(severity=sev, code=code, message=str(msg)))

def finite_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)

def need(mapping, keys, label):
    missing = [k for k in keys if k not in mapping]
    if missing:
        add("ERROR", "IN-SCHEMA", f"{label}: missing required fields {missing}.")
        return False
    return True

def audit_profile(values, label, upper=1.0):
    if not isinstance(values, list) or len(values) != 24:
        add("ERROR", "IN-SCHEDULE", f"{label} must contain exactly 24 hourly values.")
        return
    for hour, value in enumerate(values, 1):
        if not finite_number(value) or value < 0 or (upper is not None and value > upper):
            add("ERROR", "IN-SCHEDULE", f"{label} hour {hour} must be finite and within 0..{upper if upper is not None else 'infinity'}.")
            return

def audit_input(inp):
    if not isinstance(inp, dict):
        add("ERROR", "IN-SCHEMA", "Input must be a JSON object.")
        return
    if not all(isinstance(inp.get(k), dict) for k in ("location", "design", "indoor", "ventilation", "gains")):
        add("ERROR", "IN-SCHEMA", "location, design, indoor, ventilation and gains must be JSON objects.")
        return
    loc, dc, ind = inp["location"], inp["design"], inp["indoor"]
    C = inp.get("constructions", {})
    if not isinstance(C, dict) or not isinstance(inp.get("rooms"), list) or not inp["rooms"]:
        add("ERROR", "IN-SCHEMA", "constructions must be an object and rooms must be a non-empty array.")
        return
    if not need(loc, ("lat", "lon", "tz"), "location") or not need(dc, ("db", "range", "doy"), "design") or not need(ind, ("db", "rh"), "indoor"):
        return
    for label, obj, keys in (("location", loc, ("lat","lon","tz")), ("design", dc, ("db","range","doy")), ("indoor", ind, ("db","rh"))):
        for k in keys:
            if not finite_number(obj[k]):
                add("ERROR", "IN-NUM", f"{label}.{k} must be a finite number.")
    if any(not finite_number(loc[k]) for k in ("lat","lon","tz")) or any(not finite_number(dc[k]) for k in ("db","range","doy")) or any(not finite_number(ind[k]) for k in ("db","rh")):
        return
    if not -90 <= loc["lat"] <= 90 or not -180 <= loc["lon"] <= 180:
        add("ERROR", "IN-LOC", "Latitude/longitude out of range.")
    if abs(loc["lon"] - loc["tz"] * 15) > 25:
        add("WARN", "IN-TZ", f"Longitude {loc['lon']} vs time-zone meridian {loc['tz']*15}: check time zone.")
    if int(dc["doy"]) != dc["doy"] or not 1 <= dc["doy"] <= 366:
        add("ERROR", "IN-DOY", "Design day of year must be an integer from 1 to 366.")
    if dc["range"] < 0 or dc["range"] > 25:
        add("WARN", "IN-RANGE", f"Daily range {dc['range']} K unusual.")
    if not 20 <= ind["db"] <= 28:
        add("WARN", "IN-TI", f"Indoor setpoint {ind['db']} C outside usual 20-28 C band.")
    if not 30 <= ind["rh"] <= 65:
        add("WARN", "IN-RH", f"Indoor RH {ind['rh']} % outside 30-65 %.")
    if not 0 < ind["rh"] <= 100:
        add("ERROR", "IN-RH-RANGE", "Indoor RH must be greater than 0 and no more than 100 percent.")
    if not -100 <= ind["db"] <= 100 or not -100 <= dc["db"] <= 100:
        add("ERROR", "IN-TEMP", "Indoor/outdoor dry-bulb temperature is outside the supported psychrometric range.")
        return
    if dc["db"] <= ind["db"]:
        add("ERROR", "IN-DB", "Outdoor design DB is not above indoor setpoint: not a cooling design day.")
    if not dc.get("solar_basis") and "solar_series" not in dc:
        add("INFO", "IN-SOLAR", "Solar from open Hottel clear-sky model: result is PRELIMINARY until suitable design solar data replaces it.")

    for n, c in C.items():
        if not isinstance(c, dict) or not isinstance(c.get("layers"), list) or not c["layers"]:
            add("ERROR", "IN-LAYER", f"{n}: construction must contain a non-empty layers array.")
            continue
        for i, layer in enumerate(c["layers"]):
            if not isinstance(layer, dict):
                add("ERROR", "IN-LAYER", f"{n} layer {i}: layer must be an object.")
                continue
            if "r" in layer:
                if not finite_number(layer["r"]) or layer["r"] <= 0:
                    add("ERROR", "IN-RVALUE", f"{n} layer {i}: thermal resistance must be finite and positive.")
                continue
            required = ("d","k","rho","cp")
            if not need(layer, required, f"{n} layer {i}"):
                continue
            if not all(finite_number(layer[k]) for k in required):
                add("ERROR", "IN-LAYER-NUM", f"{n} layer {i}: d, k, rho and cp must be finite numbers.")
                continue
            if layer["d"] <= 0 or layer["k"] <= 0 or layer["rho"] <= 0 or layer["cp"] <= 0:
                add("ERROR", "IN-LAYER-POS", f"{n} layer {i}: thickness, conductivity, density and specific heat must be positive.")
            if not 0.02 <= layer["k"] <= 4.0:
                add("WARN", "IN-K", f"{n}: conductivity {layer['k']} W/mK outside 0.02-4.")
            if not 5 <= layer["rho"] <= 8000 or not 300 <= layer["cp"] <= 2500:
                add("WARN", "IN-RHOCP", f"{n}: density/specific heat implausible ({layer['rho']}, {layer['cp']}).")
            if not 0.003 <= layer["d"] <= 0.6:
                add("WARN", "IN-D", f"{n}: layer thickness {layer['d']} m unusual.")

    lim = inp.get("code_limits")
    if lim is not None and not isinstance(lim, dict):
        add("ERROR", "IN-CODE-LIMITS", "code_limits must be an object.")
        lim = None
    names = set()
    for idx, r in enumerate(inp["rooms"]):
        if not isinstance(r, dict):
            add("ERROR", "IN-ROOM", f"Room index {idx} must be an object.")
            continue
        if not need(r, ("name","area_m2","floor_construction"), f"room index {idx}"):
            continue
        n = str(r["name"])
        key = (r.get("floor"), r.get("apartment"), n)
        if key in names:
            add("ERROR", "IN-DUP", f"Duplicate room {key}.")
        names.add(key)
        area = r["area_m2"]
        if not finite_number(area) or area <= 0 or area > 400:
            add("ERROR", "IN-AREA", f"{n}: area must be finite, >0 and <=400 m2.")
            continue
        people = r.get("people", 0)
        if not finite_number(people) or people < 0:
            add("ERROR", "IN-PEOPLE", f"{n}: people must be a finite non-negative number.")
        elif people / area > 0.5:
            add("WARN", "IN-OCC", f"{n}: occupant density > 1 person per 2 m2.")
        for field in ("equipment_w_m2", "lighting_w_m2", "partitions_m2"):
            if field in r and (not finite_number(r[field]) or r[field] < 0):
                add("ERROR", "IN-ROOM-NUM", f"{n}: {field} must be finite and non-negative.")
        ig = r.get("internal_gains", {})
        if not isinstance(ig, dict):
            add("ERROR", "IN-INTERNAL", f"{n}: internal_gains must be an object.")
            ig = {}
        for source in ("people", "lighting"):
            cfg = ig.get(source, {})
            if not isinstance(cfg, dict):
                add("ERROR", "IN-INTERNAL", f"{n}: internal_gains.{source} must be an object.")
                continue
            schedule_key = "occupants_by_hour" if source == "people" and "occupants_by_hour" in cfg else "schedule"
            if schedule_key in cfg:
                audit_profile(cfg[schedule_key], f"{n} {source}.{schedule_key}", upper=None if schedule_key == "occupants_by_hour" else 1.0)
            for key in (("count", "sensible_w_per_person", "latent_w_per_person") if source == "people" else ("installed_w", "power_density_w_m2", "radiant_fraction")):
                if key in cfg:
                    value = cfg[key]
                    upper = 1.0 if key == "radiant_fraction" else None
                    if not finite_number(value) or value < 0 or (upper is not None and value > upper):
                        add("ERROR", "IN-INTERNAL-NUM", f"{n}: internal_gains.{source}.{key} is outside its allowed range.")
        eq_items = ig.get("equipment", [])
        if not isinstance(eq_items, list):
            add("ERROR", "IN-EQUIPMENT", f"{n}: internal_gains.equipment must be an array.")
        else:
            for ei, item in enumerate(eq_items):
                if not isinstance(item, dict):
                    add("ERROR", "IN-EQUIPMENT", f"{n}: equipment item {ei} must be an object.")
                    continue
                for key in ("input_w", "quantity"):
                    if key in item and (not finite_number(item[key]) or item[key] < 0):
                        add("ERROR", "IN-EQUIPMENT-NUM", f"{n}: equipment[{ei}].{key} must be finite and non-negative.")
                for key in ("heat_to_zone_fraction", "sensible_fraction", "radiant_fraction"):
                    if key in item and (not finite_number(item[key]) or not 0 <= item[key] <= 1):
                        add("ERROR", "IN-EQUIPMENT-FRAC", f"{n}: equipment[{ei}].{key} must be between 0 and 1.")
                for key in ("input_w", "heat_to_zone_fraction", "sensible_fraction"):
                    if key not in item:
                        add("ERROR", "IN-EQUIPMENT-REQUIRED", f"{n}: equipment[{ei}].{key} is required.")
                if "schedule" in item:
                    audit_profile(item["schedule"], f"{n} equipment[{ei}].schedule")
                else:
                    add("WARN", "IN-EQUIPMENT-SCHEDULE", f"{n}: equipment[{ei}] uses a constant 24-hour operating profile; confirm or provide a schedule.")
        pcfg = ig.get("people", {}) if isinstance(ig.get("people", {}), dict) else {}
        if finite_number(people) and people > 0 and not ("schedule" in pcfg or "occupants_by_hour" in pcfg):
            add("WARN", "IN-OCC-SCHEDULE", f"{n}: occupancy uses a constant 24-hour profile; confirm or provide an hourly schedule.")
        lcfg = ig.get("lighting", {}) if isinstance(ig.get("lighting", {}), dict) else {}
        light_basis = lcfg.get("installed_w", lcfg.get("power_density_w_m2", r.get("lighting_w_m2", inp["gains"].get("lighting_w_m2", 0))))
        if finite_number(light_basis) and light_basis > 0 and "schedule" not in lcfg:
            add("WARN", "IN-LIGHT-SCHEDULE", f"{n}: lighting uses a constant 24-hour profile; confirm or provide an hourly schedule.")
        if not eq_items and finite_number(r.get("equipment_w_m2", 0)) and r.get("equipment_w_m2", 0) > 0:
            add("WARN", "IN-EQUIP-SCHEDULE", f"{n}: legacy equipment density is constant for 24 hours; confirm or replace with equipment items and schedules.")
        cons_fields = ["floor_construction"]
        if not r.get("roof"):
            cons_fields.append("ceiling_construction")
        if finite_number(r.get("partitions_m2", 0)) and r.get("partitions_m2", 0) > 0:
            cons_fields.append("partition_construction")
        for field in cons_fields:
            if field not in r:
                add("ERROR", "IN-MISSING", f"{n}: missing {field}.")
            elif r[field] not in C:
                add("ERROR", "IN-CONS", f"{n}: construction '{r[field]}' undefined.")
        elements = list(r.get("walls", [])) + ([r["roof"]] if r.get("roof") else [])
        windows = r.get("windows", [])
        if not isinstance(elements, list) or not isinstance(windows, list):
            add("ERROR", "IN-GEOMETRY", f"{n}: walls and windows must be arrays.")
            continue
        wall_area = 0.0
        for w in elements:
            if not isinstance(w, dict) or not need(w, ("area_m2","construction"), f"{n} wall/roof"):
                continue
            if not finite_number(w["area_m2"]) or w["area_m2"] < 0:
                add("ERROR", "IN-SURFACE-AREA", f"{n}: wall/roof area must be finite and non-negative.")
                continue
            wall_area += w["area_m2"]
            if w["construction"] not in C:
                add("ERROR", "IN-CONS", f"{n}: construction '{w['construction']}' undefined.")
            if "azimuth" in w and (not finite_number(w["azimuth"]) or not 0 <= w["azimuth"] <= 360):
                add("ERROR", "IN-AZ", f"{n}: wall/roof azimuth must be between 0 and 360 degrees.")
        glass_area = 0.0
        for w in windows:
            if not isinstance(w, dict) or not need(w, ("area_m2","azimuth","shgc","u"), f"{n} window"):
                continue
            vals = (w["area_m2"],w["azimuth"],w["shgc"],w["u"])
            if not all(finite_number(v) for v in vals):
                add("ERROR", "IN-GLZ-NUM", f"{n}: window properties must be finite numbers.")
                continue
            if w["area_m2"] < 0:
                add("ERROR", "IN-GLZ-AREA", f"{n}: window area cannot be negative.")
            else:
                glass_area += w["area_m2"]
            if not 0 <= w["azimuth"] <= 360:
                add("ERROR", "IN-AZ", f"{n}: window azimuth {w['azimuth']} out of range.")
            if not 0.05 <= w["shgc"] <= 0.9 or not 0.5 <= w["u"] <= 6.5:
                add("WARN", "IN-GLZ", f"{n}: glazing U/SHGC ({w['u']}, {w['shgc']}) implausible.")
            if lim:
                if "glass_u" in lim and finite_number(lim["glass_u"]) and w["u"] > lim["glass_u"] + 1e-9:
                    add("ERROR", "CODE-U", f"{n}: glazing U {w['u']} exceeds code limit {lim['glass_u']}.")
                if "glass_shgc" in lim and finite_number(lim["glass_shgc"]) and w["shgc"] > lim["glass_shgc"] + 1e-9:
                    add("ERROR", "CODE-SHGC", f"{n}: SHGC {w['shgc']} exceeds code limit {lim['glass_shgc']}.")
        if wall_area + glass_area > 0 and glass_area / (wall_area + glass_area) > 0.6:
            add("WARN", "IN-WWR", f"{n}: window-to-wall ratio {glass_area/(wall_area+glass_area):.0%} > 60 %.")
        if glass_area and wall_area == 0:
            add("WARN", "IN-NOWALL", f"{n}: windows without any opaque wall area.")
        if lim:
            try:
                import rts_engine as R
                for w in r.get("walls", []):
                    if not isinstance(w, dict) or w.get("construction") not in C:
                        continue
                    if "wall_u" in lim:
                        u = R.u_value(C[w["construction"]]["layers"])
                        if u > lim["wall_u"] + 1e-9:
                            add("ERROR", "CODE-WALL", f"{n}: wall U {u:.3f} exceeds code limit {lim['wall_u']}.")
                if r.get("roof") and r["roof"].get("construction") in C and "roof_u" in lim:
                    u = R.u_value(C[r["roof"]["construction"]]["layers"])
                    if u > lim["roof_u"] + 1e-9:
                        add("ERROR", "CODE-ROOF", f"{n}: roof U {u:.3f} exceeds code limit {lim['roof_u']}.")
            except (KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError) as e:
                add("ERROR", "IN-CODE-CALC", f"{n}: cannot evaluate code-limit construction safely ({type(e).__name__}).")

    ven = inp["ventilation"]
    if not need(ven, ("l_s_person","l_s_m2","conditions"), "ventilation"):
        return
    for field in ("l_s_person","l_s_m2"):
        if not finite_number(ven[field]) or ven[field] < 0:
            add("ERROR", "IN-VENT-FLOW", f"ventilation.{field} must be finite and non-negative.")
    if not isinstance(ven["conditions"], list) or not ven["conditions"]:
        add("ERROR", "IN-VENT-COND", "ventilation.conditions must be a non-empty array.")
        return
    for c in ven["conditions"]:
        if not isinstance(c, dict) or not need(c, ("name","db"), "ventilation condition"):
            continue
        if not finite_number(c["db"]) or not -100 <= c["db"] <= 100:
            add("ERROR", "IN-VENT-DB", f"{c['name']}: dry-bulb must be finite and within supported range.")
            continue
        if "wb" in c:
            if not finite_number(c["wb"]) or c["wb"] > c["db"] or c["wb"] < -100:
                add("ERROR", "IN-WB", f"{c['name']}: wet-bulb must be finite and between -100 C and dry-bulb.")
        if "w_kg_kg" in c:
            w = c["w_kg_kg"]
            if not finite_number(w) or w < 0:
                add("ERROR", "IN-W", f"{c['name']}: humidity ratio must be finite and non-negative.")
            else:
                try:
                    if w > ps.w_from_rh(c["db"], 100) + 1e-6:
                        add("ERROR", "IN-W", f"{c['name']}: humidity ratio above saturation.")
                except (ValueError, ZeroDivisionError, OverflowError):
                    add("ERROR", "IN-W", f"{c['name']}: humidity state cannot be evaluated.")
        if "wb" not in c and "w_kg_kg" not in c:
            add("ERROR", "IN-HUMIDITY", f"{c['name']}: provide wb or w_kg_kg; do not infer humidity.")

    if not inp.get("floor_multipliers"):
        add("INFO", "IN-FLOORS", "No floor_multipliers: building = the listed floors only.")
    else:
        fm = inp["floor_multipliers"]
        if not isinstance(fm, dict):
            add("ERROR", "IN-FLOOR-MULT", "floor_multipliers must be an object.")
        else:
            for floor, mult in fm.items():
                if not finite_number(mult) or mult <= 0:
                    add("ERROR", "IN-FLOOR-MULT", f"{floor}: floor multiplier must be finite and positive.")

def audit_result(inp, res):
    if not isinstance(res, dict) or not need(res, ("building","rooms","apartments","floors"), "result"):
        return
    b = res["building"]
    if not isinstance(b, dict) or not isinstance(res["rooms"], list) or not isinstance(res["apartments"], list) or not isinstance(res["floors"], list):
        add("ERROR", "RES-SCHEMA", "building must be an object and rooms/apartments/floors must be arrays.")
        return
    required_b = ("sensible_kw","latent_kw","total_kw","total_tr","total_btuh","peak_hour","hourly_total_kw","components_kw","sum_of_floor_peaks_kw")
    if not need(b, required_b, "building result"):
        return
    numeric_b = ("sensible_kw","latent_kw","total_kw","total_tr","total_btuh","sum_of_floor_peaks_kw")
    for k in numeric_b:
        if not finite_number(b[k]):
            add("ERROR", "RES-NUM", f"building.{k} must be finite.")
    if any(not finite_number(b[k]) for k in numeric_b):
        return
    tol = 1e-3
    if abs(b["sensible_kw"] + b["latent_kw"] - b["total_kw"]) > tol:
        add("ERROR", "RES-SUM", "Building sensible + latent does not equal total.")
    if b["total_kw"] <= 0 or b["sensible_kw"] < 0 or b["latent_kw"] < 0:
        add("ERROR", "RES-NEG", "Building load components must be non-negative and total must be positive.")
    if b["total_kw"] > b["sum_of_floor_peaks_kw"] + tol:
        add("ERROR", "RES-COIN", "Coincident building peak exceeds the sum of floor peaks.")
    if abs(b["total_tr"] - b["total_kw"] / 3.517) > 1e-6 or abs(b["total_btuh"] - b["total_kw"] * 3412.14) > 1:
        add("ERROR", "RES-UNITS", "kW/TR/BTUh conversion inconsistent.")
    hourly = b["hourly_total_kw"]
    if not isinstance(hourly, list) or len(hourly) != 24 or not all(finite_number(v) for v in hourly):
        add("ERROR", "RES-HOURLY", "Building hourly_total_kw must contain exactly 24 finite values.")
    else:
        if not 1 <= b["peak_hour"] <= 24 or int(b["peak_hour"]) != b["peak_hour"]:
            add("ERROR", "RES-PEAK-HOUR", "Building peak_hour must be an integer from 1 to 24.")
        elif abs(hourly[int(b["peak_hour"])-1] - b["total_kw"]) > 0.005:
            add("ERROR", "RES-PEAK-MATCH", "Building total does not match the hourly value at peak_hour.")
        if any(v < -tol for v in hourly):
            add("ERROR", "RES-HOURLY-NEG", "Building hourly loads contain negative total values.")
    comps = b["components_kw"]
    if not isinstance(comps, dict) or not comps:
        add("ERROR", "RES-COMP", "Building components_kw must be a non-empty object.")
    else:
        for name, value in comps.items():
            if not finite_number(value):
                add("ERROR", "RES-COMP-NUM", f"Building component {name} is not finite.")
            elif value < -tol:
                add("ERROR", "RES-COMP-NEG", f"Building component {name} is negative.")
        # Components intentionally exclude ventilation. Do not compare their sum to total sensible load.
    for x in res["rooms"]:
        if not isinstance(x, dict):
            add("ERROR", "RES-ROOM", "Room result entry must be an object.")
            continue
        req = ("name","sensible_kw","latent_kw","total_kw","rts_sum","peak_hour","vent_kw")
        if not need(x, req, "room result"):
            continue
        vals = [x[k] for k in ("sensible_kw","latent_kw","total_kw","rts_sum","vent_kw")]
        if not all(finite_number(v) for v in vals):
            add("ERROR", "RES-ROOM-NUM", f"{x['name']}: room result contains non-finite values.")
            continue
        if abs(x["rts_sum"] - 1) > 1e-6:
            add("ERROR", "RES-RTS", f"{x['name']}: radiant series sums to {x['rts_sum']:.6f}, not 1.")
        if abs(x["sensible_kw"] + x["latent_kw"] - x["total_kw"]) > tol:
            add("ERROR", "RES-SUM", f"{x['name']}: sensible+latent != total.")
        if x["total_kw"] <= 0 or x["sensible_kw"] < 0 or x["latent_kw"] < 0:
            add("ERROR", "RES-NEG", f"{x['name']}: non-positive total or negative load component.")
        if x["vent_kw"] < 0:
            add("ERROR", "RES-VENT-NEG", f"{x['name']}: ventilation load cannot be negative after cooling-load clipping.")
        if x["total_kw"] > 0 and x["vent_kw"] > 0.8 * x["total_kw"]:
            add("WARN", "RES-VENT", f"{x['name']}: ventilation is {x['vent_kw']/x['total_kw']:.0%} of room load; check airflow basis.")
        if not finite_number(x["peak_hour"]) or not 1 <= x["peak_hour"] <= 24:
            add("ERROR", "RES-PEAK", f"{x['name']}: peak hour must be between 1 and 24.")
    for a in res["apartments"]:
        if not isinstance(a, dict) or not need(a, ("name","total_kw","sum_of_member_peaks_kw"), "apartment result"):
            continue
        if finite_number(a["total_kw"]) and finite_number(a["sum_of_member_peaks_kw"]) and a["total_kw"] > a["sum_of_member_peaks_kw"] + tol:
            add("ERROR", "RES-COIN2", f"Apartment {a['name']}: coincident peak above sum of member peaks.")
    if res.get("status") == "preliminary":
        add("INFO", "RES-PRELIM", "Result status is PRELIMINARY (open solar model): not for equipment selection or submission.")
    if b.get("floors", 0) > 1 and len(res["floors"]) == 1:
        add("INFO", "RES-TYP", "Building represents multiple identical typical floors; confirm roof, ground floor and common areas are included.")

def audit_extracted(inp, ex):
    if not isinstance(ex, dict):
        add("ERROR", "DXF-SCHEMA", "Extracted DXF data must be an object.")
        return
    for w in ex.get("warnings", []):
        add("WARN", "DXF", w)
    stated = [l for l in ex.get("room_labels", []) if isinstance(l, dict) and finite_number(l.get("stated_area_m2")) and l["stated_area_m2"] > 0]
    closed = ex.get("closed_polylines", [])
    unmatched = 0
    for label in stated:
        near = [c for c in closed if isinstance(c, dict) and finite_number(c.get("area_m2")) and abs(c["area_m2"] - label["stated_area_m2"]) / label["stated_area_m2"] < 0.05]
        if not near:
            unmatched += 1
    if stated and unmatched:
        add("WARN", "DXF-AREA", f"{unmatched} of {len(stated)} stated areas have no closed polyline within 5 %: mark Unverified.")
    tot_in = sum(r.get("area_m2", 0) for r in inp.get("rooms", []) if isinstance(r, dict) and finite_number(r.get("area_m2")))
    add("INFO", "DXF-TOTAL", f"Rooms in the load input total {tot_in:.1f} m2.")

def audit_report(rep):
    if not isinstance(rep, dict):
        add("ERROR", "REP-SCHEMA", "Report must be a JSON object.")
        return
    allowed_status = {"final", "preliminary", "partial", "weather_based"}
    m = rep.get("meta", {})
    if not isinstance(m, dict):
        add("ERROR", "REP-META", "Report meta must be an object.")
        return
    st = m.get("status")
    if st not in allowed_status:
        add("ERROR", "REP-STATUS", f"meta.status must be one of {sorted(allowed_status)}.")
    if st == "partial" and rep.get("results", {}).get("building"):
        add("ERROR", "REP-PARTIAL", "Partial report must withhold the building result.")
    if st == "preliminary" and not m.get("preliminary_reason"):
        add("ERROR", "REP-PRELIM", "Preliminary report needs meta.preliminary_reason.")
    if st == "weather_based" and (not m.get("weather_source") or not m.get("weather_date")):
        add("ERROR", "REP-WEATHER", "Weather-based report must identify the weather provider and date.")
    values = rep.get("values", [])
    if not isinstance(values, list):
        add("ERROR", "REP-VALUES", "Report values must be an array.")
        values = []
    if st == "final" and any(isinstance(v, dict) and v.get("tag") in ("Assumed","Unverified") and v.get("core") for v in values):
        add("ERROR", "REP-FINAL", "Final status with core inputs tagged Assumed/Unverified.")
    for v in values:
        if not isinstance(v, dict):
            add("ERROR", "REP-VALUE", "Each report value must be an object.")
            continue
        if v.get("tag") not in TAGS:
            add("ERROR", "REP-TAG", f"Value '{v.get('name')}' has missing/invalid tag '{v.get('tag')}'.")
        if not v.get("source"):
            add("ERROR", "REP-SRC", f"Value '{v.get('name')}' has no source.")
    txt = json.dumps(rep, ensure_ascii=False)
    if re.search(r"[\u0600-\u06ff]", txt):
        add("ERROR", "REP-LANG", "Arabic characters found: the PDF report must be English only.")
    if re.search(r"\bRTS\b|Heat Balance", txt) and not rep.get("method_executed"):
        add("WARN", "REP-METHOD", "Report names RTS/Heat Balance: confirm method_executed is set from engine output.")
    if not rep.get("references"):
        add("ERROR", "REP-REF", "No references listed.")
    if not rep.get("assumptions"):
        add("WARN", "REP-ASM", "No assumptions listed.")

def run(inp, res, rep=None, ex=None):
    F.clear()
    try:
        audit_input(inp)
        audit_result(inp, res)
        if ex is not None:
            audit_extracted(inp, ex)
        if rep is not None:
            audit_report(rep)
    except Exception as exc:
        # Fail closed: an audit exception is itself blocking and must never be mistaken for a clean audit.
        add("ERROR", "AUDIT-INTERNAL", f"Audit could not complete safely ({type(exc).__name__}: {exc}).")
    return list(F)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("input"); ap.add_argument("result"); ap.add_argument("report", nargs="?")
    ap.add_argument("--extracted"); ap.add_argument("-o", default="audit.json")
    a = ap.parse_args()
    with open(a.input, encoding="utf-8") as f: inp = json.load(f)
    with open(a.result, encoding="utf-8") as f: res = json.load(f)
    rep = None
    ex = None
    if a.report:
        with open(a.report, encoding="utf-8") as f: rep = json.load(f)
    if a.extracted:
        with open(a.extracted, encoding="utf-8") as f: ex = json.load(f)
    out = run(inp, res, rep, ex)
    with open(a.o, "w", encoding="utf-8") as f: json.dump(out, f, indent=1, ensure_ascii=False)
    for finding in sorted(out, key=lambda x: ["ERROR","WARN","INFO"].index(x["severity"])):
        print(f"{finding['severity']:5} {finding['code']:16} {finding['message']}")
    errors = sum(x["severity"] == "ERROR" for x in out)
    warnings = sum(x["severity"] == "WARN" for x in out)
    print(f"\n{errors} error(s), {warnings} warning(s). " + ("BLOCKED: fix errors before issuing." if errors else "No blocking errors."))
    sys.exit(1 if errors else 0)
