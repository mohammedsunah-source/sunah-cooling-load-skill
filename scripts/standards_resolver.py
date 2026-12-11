#!/usr/bin/env python3
"""Apply scope-checked SBC/ASHRAE design defaults to a residential RTS input.

This resolver never guesses building use, climate zone, room types, or code scope.
It writes equivalent thermal resistance (not a fictitious insulation product),
tags every resolved value, and returns a transparent resolution register.
"""
import argparse
import copy
import json
import math

SBC602_2024_ZONE1 = {
    "roof_u_max": 0.272,
    "mass_wall_u_max": 0.403,
    "glazing_u_max_by_ratio": [(25.0, 2.668), (50.0, 2.38), (100.0, 1.87)],
    "glazing_shgc_max": 0.25,
    "source": "Saudi Building Code residential technical guide, SBC 602 Table 5.2, Zone 1, pp. 173-174; confirm adopted edition and exact assembly category."
}
ASHRAE_622_2022_SOURCE = "ANSI/ASHRAE Standard 62.2-2022, Equation 4-1b (only where accepted by AHJ/project): Qtot = 0.15 Afloor + 3.5 (Nbr + 1) L/s."
SBC_SOURCE_URL = "https://sbc.gov.sa/ar/BC/Lists/SBCTechnicalEvidence/Attachments/179/الدليل%20الاسترشادي%20للكود%20السعودي%20للمباني%20السكنية%20SBC%201101-1102%20للمقاولين.pdf"
ASHRAE_622_SOURCE_URL = "https://www.ashrae.org/Technical-Resources/Bookstore/Standards-62-1-62-2"

def _finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)

def _add_register(inp, name, value, unit, tag, source, use):
    row = dict(name=name, value=round(value, 6) if isinstance(value, float) else value,
               unit=unit, tag=tag, source=source, use=use)
    inp.setdefault("register", []).append(row)
    return row

def _existing_r(layers):
    total = 0.0
    for layer in layers:
        if "r" in layer:
            if not _finite(layer["r"]) or layer["r"] <= 0:
                raise ValueError("Existing construction contains invalid R layer.")
            total += layer["r"]
        else:
            for key in ("d", "k"):
                if not _finite(layer.get(key)) or layer[key] <= 0:
                    raise ValueError("Existing construction has invalid thickness/conductivity.")
            total += layer["d"] / layer["k"]
    return total

def _add_equivalent_r(construction, target_u, name, source):
    # rts_engine.u_value includes exterior and interior surface films.
    film_r = 1.0 / 17.0 + 1.0 / 8.29
    target_total_r = 1.0 / target_u
    required_r = target_total_r - film_r - _existing_r(construction["layers"])
    if required_r > 1e-9:
        construction["layers"].append({
            "r": required_r,
            "tag": "Code-Based",
            "description": "Equivalent additional continuous thermal resistance; not an as-built insulation product or thickness.",
            "source": source
        })
    # If the drawn assembly is already more insulating, do not degrade it.
    return max(required_r, 0.0), target_u

def resolve(inp):
    out = copy.deepcopy(inp)
    cfg = out.get("design", {}).get("standard_defaults", {})
    if not cfg:
        return out, {"applied": [], "unresolved": ["No design.standard_defaults scope declaration; no automatic code defaults applied."]}
    if cfg.get("building_type") != "residential_low_rise":
        raise ValueError("SBC 602 resolver only supports explicitly declared residential_low_rise projects.")
    if cfg.get("climate_zone") != 1:
        raise ValueError("This resolver release supports SBC 602 climate Zone 1 only; no extrapolation to other zones.")
    floors = {str(r.get("floor", "F1")) for r in out.get("rooms", [])}
    if len(floors) > 3:
        raise ValueError("SBC 602 low-rise scope is limited here to buildings of three floors or less.")
    if cfg.get("conditioned_envelope") is not True:
        raise ValueError("Declare conditioned_envelope=true and confirm the applicable SBC 602 table category.")
    ratio = cfg.get("glazing_to_gross_wall_percent")
    if not _finite(ratio) or not 0 <= ratio <= 100:
        raise ValueError("glazing_to_gross_wall_percent (0..100) is required to select the correct SBC Table 5.2 row.")
    limits = SBC602_2024_ZONE1
    glazing_u = next(v for upper, v in limits["glazing_u_max_by_ratio"] if ratio <= upper)
    roles = cfg.get("construction_roles", {})
    out["code_limits"] = {"roof_u": limits["roof_u_max"], "wall_u": limits["mass_wall_u_max"], "glass_u": glazing_u, "glass_shgc": limits["glazing_shgc_max"]}
    applied = []
    for role, target, label in (
        ("roof", limits["roof_u_max"], "SBC 602 Zone 1 conditioned roof Umax"),
        ("mass_wall", limits["mass_wall_u_max"], "SBC 602 Zone 1 above-grade mass wall Umax")
    ):
        name = roles.get(role)
        if not name or name not in out.get("constructions", {}):
            raise ValueError("construction_roles." + role + " must identify an existing construction.")
        added_r, _ = _add_equivalent_r(out["constructions"][name], target, label, limits["source"])
        row = _add_register(out, label, target, "W/m2.K", "Code-Based", limits["source"] + " " + SBC_SOURCE_URL,
                            "Design envelope target; equivalent R added only if the drawing-based assembly is less insulating.")
        applied.append(dict(name=label, target_u=target, added_equivalent_r_m2k_w=round(added_r, 6), register=row))
    for room in out.get("rooms", []):
        for window in room.get("windows", []):
            changed = False
            if "u" not in window:
                window["u"] = glazing_u
                changed = True
            if "shgc" not in window:
                window["shgc"] = limits["glazing_shgc_max"]
                changed = True
            if changed:
                applied.append(dict(name="Generic vertical fenestration default", room=room.get("name"),
                                    u_w_m2k=window["u"], shgc=window["shgc"]))
                _add_register(out, "Vertical glazing U-value", window["u"], "W/m2.K", "Code-Based",
                              limits["source"] + " " + SBC_SOURCE_URL, "SBC 602 Table 5.2; ratio band " + str(ratio) + "%.")
                _add_register(out, "Vertical glazing SHGC", window["shgc"], "-", "Code-Based",
                              limits["source"] + " " + SBC_SOURCE_URL, "SBC 602 Table 5.2 Zone 1.")
    # ASHRAE Fundamentals residential aggregate peak internal gains.
    agg_cfg = cfg.get("residential_internal_gains", {})
    if agg_cfg:
        if agg_cfg.get("basis") != "ASHRAE_FUNDAMENTALS_2025_CH17_AGGREGATE":
            raise ValueError("Unsupported residential_internal_gains basis; do not substitute an unverified table.")
        n_occ = agg_cfg.get("occupants")
        if not isinstance(n_occ, int) or isinstance(n_occ, bool) or n_occ < 1:
            raise ValueError("residential_internal_gains.occupants must be an explicit positive integer.")
        allocation = agg_cfg.get("allocation_weights")
        if not isinstance(allocation, dict) or not allocation:
            raise ValueError("Explicit allocation_weights by room name are required for aggregate residential gains.")
        schedule = agg_cfg.get("schedule")
        if not isinstance(schedule, list) or len(schedule) != 24 or any(not _finite(v) or not 0 <= v <= 1 for v in schedule) or max(schedule) <= 0:
            raise ValueError("A documented 24-hour residential internal-gain schedule (0..1) is required.")
        rooms_by_name = {r.get("name"): r for r in out.get("rooms", [])}
        if set(allocation) - set(rooms_by_name):
            raise ValueError("Aggregate internal-gain allocation references unknown room names.")
        if any(not _finite(v) or v < 0 for v in allocation.values()) or abs(sum(allocation.values()) - 1.0) > 1e-6:
            raise ValueError("Aggregate internal-gain allocation weights must be non-negative and sum to 1.0.")
        if any(r.get("people", 0) or r.get("lighting_w_m2", 0) or r.get("equipment_w_m2", 0) or r.get("internal_gains") for r in out.get("rooms", [])):
            raise ValueError("Aggregate residential gains cannot be combined with separately modelled people/lighting/equipment; remove duplicates first.")
        area_cf = sum(r["area_m2"] for r in out.get("rooms", []))
        q_s = 136.0 + 2.2 * area_cf + 22.0 * n_occ
        q_l = 20.0 + 0.22 * area_cf + 12.0 * n_occ
        for room_name, weight in allocation.items():
            room = rooms_by_name[room_name]
            room.setdefault("internal_gains", {})["aggregate_residential"] = {
                "sensible_w": q_s * weight, "latent_w": q_l * weight,
                "schedule": schedule, "radiant_fraction": agg_cfg.get("radiant_fraction", 0.30)
            }
        source = "ASHRAE Handbook—Fundamentals 2025, Chapter 17, Residential Cooling and Heating Load Calculations; aggregate peak SI equations q_ig,s = 136 + 2.2 A_cf + 22 N_oc W and q_ig,l = 20 + 0.22 A_cf + 12 N_oc W."
        _add_register(out, "Aggregate residential internal sensible gain", q_s, "W", "Standard-Based", source,
                      "Aggregate peak estimate; allocated by explicit user-provided room weights; hourly schedule is an explicit modelling input.")
        _add_register(out, "Aggregate residential internal latent gain", q_l, "W", "Standard-Based", source,
                      "Aggregate peak estimate; allocated by explicit user-provided room weights; hourly schedule is an explicit modelling input.")
        applied.append(dict(name="ASHRAE residential aggregate internal gains", sensible_w=round(q_s, 3),
                            latent_w=round(q_l, 3), occupants=n_occ, conditioned_area_m2=round(area_cf, 3),
                            allocation_weights=allocation, schedule_basis="explicit user-supplied 24-hour profile"))
    # Occupant count fallback: bedrooms + 1, only if room types are explicit and aggregate gains are not selected.
    room_types = [str(r.get("room_type", "")).lower() for r in out.get("rooms", [])]
    bedrooms = [r for r in out.get("rooms", []) if str(r.get("room_type", "")).lower() in ("bedroom", "sleeping")]
    if not agg_cfg and bedrooms and any(t in ("living", "living_room", "family") for t in room_types) and all("people" not in r for r in out.get("rooms", [])):
        total_occ = len(bedrooms) + 1
        for room in out["rooms"]:
            if "people" not in room:
                typ = str(room.get("room_type", "")).lower()
                room["people"] = 1 if typ in ("bedroom", "sleeping") else (1 if typ in ("living", "living_room", "family") else 0)
        _add_register(out, "Estimated residential design occupants", total_occ, "persons", "Standard-Based",
                      "ASHRAE Handbook—Fundamentals 2025, Chapter 17, Residential Cooling and Heating Load Calculations.",
                      "Fallback Noc = number of bedrooms + 1; allocated one per bedroom and one to living/family room.")
        applied.append(dict(name="Residential occupant count", total=total_occ, basis="bedrooms + 1"))
    elif not agg_cfg:
        applied.append(dict(name="Residential occupant count", unresolved="Explicit room_type tags for bedrooms and living/family room are required; no inference from room names."))
    # Optional whole-dwelling ventilation method, allocated uniformly by conditioned floor area.
    if cfg.get("ventilation_basis") == "ASHRAE_62.2_2022_4_1b":
        n_bed = cfg.get("bedroom_count")
        if not isinstance(n_bed, int) or isinstance(n_bed, bool) or n_bed < 0:
            raise ValueError("bedroom_count integer is required for ASHRAE 62.2 Eq. 4-1b.")
        area = sum(r["area_m2"] for r in out["rooms"])
        if not _finite(area) or area <= 0:
            raise ValueError("Conditioned room area must be positive for ventilation calculation.")
        q_total = 0.15 * area + 3.5 * (n_bed + 1)
        v = out.setdefault("ventilation", {})
        v["l_s_person"] = 0.0
        v["l_s_m2"] = q_total / area
        _add_register(out, "Whole-dwelling ventilation rate", q_total, "L/s", "Standard-Based",
                      ASHRAE_622_2022_SOURCE + " " + ASHRAE_622_SOURCE_URL,
                      "Whole-dwelling rate allocated to conditioned rooms in proportion to floor area; verify local adoption and exhaust/infiltration-credit provisions.")
        applied.append(dict(name="ASHRAE 62.2 whole-dwelling ventilation", total_l_s=round(q_total, 3), allocation="proportional to room area"))
    return out, {"applied": applied, "unresolved": []}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("-o", default="resolved_input.json")
    ap.add_argument("--manifest", default="defaults_manifest.json")
    args = ap.parse_args()
    with open(args.input, encoding="utf-8") as f:
        inp = json.load(f)
    resolved, manifest = resolve(inp)
    with open(args.o, "w", encoding="utf-8") as f:
        json.dump(resolved, f, indent=2, ensure_ascii=False)
    with open(args.manifest, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
