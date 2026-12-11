#!/usr/bin/env python3
"""Assemble report.json from engine input + result + audit (no hand-typed numbers).
Usage: assemble_report.py input.json result.json audit.json -o report.json
input.json must carry: "meta" (title, project, client, location, report_no, revision, date, prepared_by), "register" (values with tag/source/use),
optional "scope" [paragraphs], "references" [..], "assumptions" [..], "limitations" [..]."""
import json, argparse, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rts_engine as R
COMPN = {"solar_glass": "Solar through glass", "glass_cond": "Glass conduction", "walls": "Walls", "roof": "Roof", "people": "People (sensible)", "lighting": "Lighting", "equipment": "Equipment"}
def f2(x): return f"{x:.2f}"
CAPTION = ("Heat map of the calculated space cooling load at each room's own peak, drawn on the DXF plan. Room totals are exact results of the study; the colour gradient inside a room is INDICATIVE: the glazing-related load (solar + glass conduction) is spread with distance from that room's glazing and the remainder uniformly, preserving the room total. Rooms with no wall between them on the drawing are separated by their stated areas. Grey = not in the study. Blue lines = glazing.")
def build(inp, res, audit, plan=None):
    b = res["building"]; m = dict(inp["meta"]); errs = [a for a in audit if a["severity"] == "ERROR"]
    if errs: sys.exit("Audit has blocking errors; fix them before assembling: " + "; ".join(e["code"] for e in errs))
    m["status"] = res.get("status", "preliminary")
    if m["status"] == "preliminary": m.setdefault("preliminary_reason", "Solar data from the open clear-sky model (not measured/ASHRAE design solar series); construction and internal-load inputs as tagged. Not for equipment selection or code submission.")
    d = res["defaults_used"]; fr = d["radiant_fractions"]
    if m["status"] == "weather_based":
        ws = res.get("weather_source") or {}
        m["weather_source"] = ws.get("provider", "Open weather source")
        m["weather_date"] = ws.get("date", "")
        m["weather_grid"] = str(ws.get("grid_latitude", "")) + " / " + str(ws.get("grid_longitude", ""))
    rep = dict(meta=m, method_executed=True, charts=[], sections=[])
    rep["summary"] = [f"Method: {res['method']}"]
    if res.get("status") == "final":
        rep["summary"].append("FINAL CALCULATION ON DOCUMENTED CODE/STANDARD DESIGN BASIS. Where project-specific inputs were not shown, applicable cited code/ASHRAE defaults were used and tagged; this is a design-basis result, not a claim of as-built verification.")
    rep["summary"] += [
        f"Coincident building peak at hour {b['peak_hour']}: sensible {f2(b['sensible_kw'])} kW, latent {f2(b['latent_kw'])} kW, total {f2(b['total_kw'])} kW = {f2(b['total_tr'])} TR ({b['total_btuh']:,.0f} BTU/h) for {b['floors']} floor(s), {b['area_m2']:.0f} m2.",
        f"Sum of floor peaks {f2(b['sum_of_floor_peaks_kw'])} kW; the coincident value is the design basis. {b['w_per_m2_sanity_only']:.0f} W/m2 is shown for sanity only.",
        f"Automated audit: {sum(a['severity']=='ERROR' for a in audit)} errors, {sum(a['severity']=='WARN' for a in audit)} warnings, {sum(a['severity']=='INFO' for a in audit)} notes (appendix)."]
    S = rep["sections"]
    if res.get("status") == "final":
        basis = res.get("design_basis") or {}
        S.append(dict(title="Code/Standard Design Assumptions", paragraphs=[
            "Project-specific information not present in the drawings was completed using applicable code limits and ASHRAE standard design defaults. These are documented design assumptions and must not be interpreted as verified installed product data.",
            "Weather basis: " + basis.get("weather_reference", "") + ".",
            "Envelope basis: " + basis.get("code_reference", "") + ".",
            "Internal gains / occupancy / ventilation basis: " + basis.get("standard_reference", "") + "."
        ], table=dict(columns=["Input", "Value", "Unit", "Tag", "Source"], rows=[
            [v.get("name", ""), str(v.get("value", "")), v.get("unit", ""), v.get("tag", ""), v.get("source", "")]
            for v in inp.get("register", []) if v.get("tag") in ("Code-Based", "Standard-Based", "Assumed")
        ])))
    if inp.get("scope"): S.append(dict(title="1. Project and scope", paragraphs=inp["scope"]))
    S.append(dict(title="2. Calculation method", paragraphs=[res["method"],
        f"Radiant fractions: people {fr['people']}, lighting {fr['lighting']}, equipment {fr['equipment']}, conduction {fr['conduction']}, solar {fr['solar']}. Interior film hi {d['film_coeffs']['hi']} W/m2K (hc {d['film_coeffs']['hc']}, hr {d['film_coeffs']['hr']}); exterior ho {d['film_coeffs']['ho']} W/m2K.",
        "Radiant time series are computed per room from a periodic zone heat balance, so each series reflects that room's real construction (sums to 1.0). Outdoor air is calculated psychrometrically at the worst listed outdoor condition. Solar gains use the same radiant series (no separate solar RTS). Floors, partitions and ceilings are adiabatic mass. No ground contact and no infiltration unless listed.",
        f"Solar basis: {res['solar_basis']}."]))
    ind = res["indoor"]
    S.append(dict(title="3. Design conditions", paragraphs=[], table=dict(columns=["Item", "Value"], rows=[
        ["Location", inp["location"].get("name", "")], ["Latitude / longitude / elevation", f"{inp['location']['lat']} / {inp['location']['lon']} / {inp['location'].get('elev_m',0)} m"],
        ["Outdoor weather basis", (f"ERA5 historical extreme day {inp['design']['weather_profile']['weather_source']['date']}; max {max(inp['design']['weather_profile']['hourly']['dry_bulb_c']):.1f} C; grid {inp['design']['weather_profile']['weather_source'].get('grid_latitude')} / {inp['design']['weather_profile']['weather_source'].get('grid_longitude')}" if inp['design'].get('weather_profile') else f"{inp['design']['db']} C / daily range {inp['design']['range']} K / DOY {inp['design']['doy']}")],
        ["Indoor DB / RH / humidity ratio", f"{ind['db']} C / {ind['rh']} % / {ind['w_kg_kg']*1000:.2f} g/kg"], ["Pressure", f"{ind['pressure_kpa']:.2f} kPa"]] +
        [[f"Ventilation condition: {c['name']}", f"DB {c['db']} C, " + (f"WB {c['wb']} C" if 'wb' in c else f"W {c['w_kg_kg']*1000:.1f} g/kg")] for c in inp["ventilation"]["conditions"]])))
    if inp["design"].get("weather_profile"):
        ws = inp["design"]["weather_profile"].get("weather_source", {})
        S[-1]["paragraphs"].append("Weather source: " + ws.get("provider", "") + "; dataset: " + ws.get("dataset", "") + "; date: " + ws.get("date", "") + "; timezone: " + ws.get("timezone", "") + ". ERA5 is gridded reanalysis, not station observation or percentile design weather; this is an extreme-day stress test, not the code design condition.")
    rows = []
    for n, c in inp["constructions"].items():
        rows.append([n, f"{res['u_values'][n]:.3f}", f"{c.get('absorptance','-')}", "; ".join(f"{L['d']*1000:.0f} mm k={L['k']}" if 'd' in L else f"R={L['r']}" for L in c["layers"])])
    S.append(dict(title="4. Envelope constructions (outside to inside)", paragraphs=["U-values include films and are computed from the layers below; they are not code limits."], table=dict(columns=["Construction", "U W/m2K", "Absorptance", "Layers"], rows=rows)))
    rows = [[r["name"], r.get("floor", ""), r.get("apartment", ""), f"{r['area_m2']:.1f}", str(r.get("people", 0)), f"{sum(w['area_m2'] for w in r.get('windows', [])):.1f}",
             ", ".join(f"{w['azimuth']:.0f} deg" for w in r.get("windows", [])) or "-", f"{r.get('equipment_w_m2', 0)}", f"{r.get('lighting_w_m2', inp['gains'].get('lighting_w_m2', 0))}"] for r in inp["rooms"]]
    S.append(dict(title="5. Rooms, glazing and internal loads", paragraphs=[f"People: {inp['gains']['person_sensible_w']} W sensible and {inp['gains']['person_latent_w']} W latent each. Ventilation: {inp['ventilation']['l_s_person']} L/s per person + {inp['ventilation']['l_s_m2']} L/s per m2."],
                  table=dict(columns=["Room", "Floor", "Apt", "Area m2", "People", "Glass m2", "Glass azimuth", "Equip W/m2", "Light W/m2"], rows=rows)))
    rows = [[x["name"], x["apartment"], f"{x['area_m2']:.1f}", f2(x["sensible_kw"]), f2(x["latent_kw"]), f2(x["total_kw"]), f"{x['total_kw']/3.517:.2f}", str(x["peak_hour"]), f"{x['vent_l_s']:.1f}", str(x["rts_first6"][0])] for x in res["rooms"]]
    S.append(dict(title="6. Room results (each room at its own peak)", paragraphs=["Room peaks occur at different hours and must not be summed for the apartment or building load."], table=dict(columns=["Room", "Apt", "Area m2", "Sens kW", "Lat kW", "Total kW", "TR", "Peak h", "OA L/s", "RTS r0"], rows=rows)))
    ig_rows = []
    for x in res["rooms"]:
        q = x.get("internal_gains_peak_w", {})
        ig_rows.append([x["name"], str(x["peak_hour"]), f2(q.get("people_sensible", 0)), f2(q.get("people_latent", 0)), f2(q.get("lighting", 0)), f2(q.get("equipment_sensible", 0)), f2(q.get("equipment_latent", 0))])
    S.append(dict(title="6A. Internal heat gains by source (room peak)", paragraphs=["Values are source heat gains in W at each room's own peak hour, before the RTS radiant time delay is applied. They are not interchangeable with the component cooling-load values in the room results table."], table=dict(columns=["Room", "Peak h", "People sens W", "People latent W", "Lighting W", "Equipment sens W", "Equipment latent W"], rows=ig_rows)))
    basis_rows = [[x["name"], str(x.get("internal_schedule_basis", {}).get("people", "-")), str(x.get("internal_schedule_basis", {}).get("lighting", "-")), "; ".join(x.get("internal_schedule_basis", {}).get("equipment", [])) or "-"] for x in res["rooms"]]
    S.append(dict(title="6B. Internal load schedule basis", paragraphs=["constant_full_day_assumption means the input was held at full value for all 24 hours; it is not an ASHRAE occupancy profile or measured operating schedule."], table=dict(columns=["Room", "People profile", "Lighting profile", "Equipment profile"], rows=basis_rows)))
    rows = [[a["floor"], a["name"], f"{a['area_m2']:.1f}", f2(a["sensible_kw"]), f2(a["latent_kw"]), f2(a["total_kw"]), f"{a['total_kw']/3.517:.2f}", str(a["peak_hour"]), f2(a["sum_of_member_peaks_kw"])] for a in res["apartments"]]
    S.append(dict(title="7. Apartment / zone results (coincident)", paragraphs=[], table=dict(columns=["Floor", "Apartment", "Area m2", "Sens kW", "Lat kW", "Total kW", "TR", "Peak h", "Sum of room peaks kW"], rows=rows)))
    rows = [[f["name"], str(f["multiplier"]), f"{f['area_m2']:.1f}", f2(f["sensible_kw"]), f2(f["latent_kw"]), f2(f["total_kw"]), f"{f['total_kw']/3.517:.2f}", str(f["peak_hour"]), f2(f["vent_kw"])] for f in res["floors"]]
    S.append(dict(title="8. Floor results (coincident, one floor)", paragraphs=[], table=dict(columns=["Floor", "Multiplier", "Area m2", "Sens kW", "Lat kW", "Total kW", "TR", "Peak h", "Outdoor air kW"], rows=rows)))
    comp = b["components_kw"]; tot_s = b["sensible_kw"]
    rows = [[COMPN[c], f2(comp[c]), f"{comp[c]/b['total_kw']*100:.1f} %"] for c in COMPN] + [["Outdoor air (sensible + latent)", f2(sum(f["vent_kw"] * f["multiplier"] for f in res["floors"])), f"{sum(f['vent_kw']*f['multiplier'] for f in res['floors'])/b['total_kw']*100:.1f} %"]]
    S.append(dict(title="9. Building load breakdown at the coincident peak", paragraphs=[f"Peak hour {b['peak_hour']}; {b['floors']} floor(s)."], table=dict(columns=["Component", "kW", "Share"], rows=rows)))
    ig = b.get("internal_gains_kw", {})
    ig_rows = [[name.replace("_", " ").title(), f2(ig.get(key, 0)), ""] for key, name in [
        ("people_sensible", "People sensible heat gain"), ("people_latent", "People latent heat gain"),
        ("lighting", "Lighting heat gain"), ("equipment_sensible", "Equipment sensible heat gain"),
        ("equipment_latent", "Equipment latent heat gain")]]
    S.append(dict(title="9A. Internal heat gains by source at the building coincident peak", paragraphs=["Source heat gains in kW at the building peak hour, before applying radiant time-series delay. These are a diagnostic source breakdown, not a separate additive cooling-load subtotal."], table=dict(columns=["Internal source", "Heat gain kW", "Note"], rows=ig_rows)))
    if res.get("sensitivity"):
        S.append(dict(title="10. Sensitivity of the building total", paragraphs=["One-at-a-time changes to the least certain inputs."], table=dict(columns=["Case", "Total kW", "Change %"], rows=[[s["case"], f2(s["total_kw"]), f"{s['delta_pct']:+.1f}"] for s in res["sensitivity"]])))
    S.append(dict(title="Appendix A. Automated audit", paragraphs=["Every check below was executed by scripts/audit.py before this report was issued."], table=dict(columns=["Severity", "Code", "Finding"], rows=[[a["severity"], a["code"], a["message"]] for a in audit] or [["-", "-", "No findings"]])))
    S.append(dict(title="Appendix B. Radiant time series (first six terms, per room)", paragraphs=["r(0)..r(5): fraction of a radiant gain released to the air in each following hour. Each full 24-term series sums to 1.0 (verified)."],
                  table=dict(columns=["Room", "r0", "r1", "r2", "r3", "r4", "r5", "Sum(24)"], rows=[[x["name"]] + [f"{v:.3f}" for v in x["rts_first6"]] + [f"{x['rts_sum']:.4f}"] for x in res["rooms"]])))
    rep["values"] = inp["register"]
    rep["results"] = dict(rooms=[dict(name=f"{x['apartment']} / {x['name']}", area_m2=x["area_m2"], sensible_kw=x["sensible_kw"], latent_kw=x["latent_kw"], total_kw=x["total_kw"]) for x in res["rooms"]],
                          building=dict(sensible_kw=b["sensible_kw"], latent_kw=b["latent_kw"], total_kw=b["total_kw"]),
        weather_source=res.get("weather_source"))
    rep["charts"] = [dict(type="hourly", title="Building cooling load over the design day (kW)", series={"Building": b["hourly_total_kw"]}),
                     dict(type="hourly", title="Internal heat gain profiles at the building (kW)", series=b.get("internal_gains_hourly_kw", {})),
                     dict(type="bar", title="Load components at the peak hour (kW)", labels=list(COMPN.values()), values=[round(comp[c], 2) for c in COMPN])]
    if plan: rep["figures"] = [dict(path=plan, title="Cooling load distribution on the floor plan", caption=CAPTION)]
    rep["assumptions"] = inp.get("assumptions", []); rep["limitations"] = inp.get("limitations", []) + ["Engine validation status: checked informally against ASHRAE 140 Case 600/900 reference ranges on design days only (see validation/README.md); not a certified benchmark and not compared with HAP. For questions contact mohammed.sunah@gmail.com."]; rep["references"] = inp.get("references", [])
    return rep
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("input"); ap.add_argument("result"); ap.add_argument("audit"); ap.add_argument("-o", default="report.json"); ap.add_argument("--plan", help="PNG from plan_heatmap.py"); a = ap.parse_args()
    rep = build(json.load(open(a.input)), json.load(open(a.result)), json.load(open(a.audit)), a.plan); json.dump(rep, open(a.o, "w"), indent=1, ensure_ascii=False); print("report.json written:", a.o)
