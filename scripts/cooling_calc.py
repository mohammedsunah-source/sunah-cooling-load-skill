#!/usr/bin/env python3
"""SUNAH open design-day cooling-load engine (stdlib only).
METHOD (declare this in every report): steady-state hourly design day. Hottel clear-sky solar model + Liu-Jordan
diffuse + isotropic sky on vertical surfaces; sol-air temperature for opaque elements; glazing Q = A[U(To-Ti)+SHGC*I].
NO thermal-mass time lag. This is NOT ASHRAE RTS or Heat Balance and must never be called that.
Result status is always PRELIMINARY unless weather/solar inputs are measured design data AND the user accepts the method.
Usage: cooling_calc.py input.json -o result.json [--sensitivity]
Input schema: see references/calculation-method.md."""
import json, math, sys, argparse

# fraction of daily range subtracted from design DB by hour (1..24) - ASHRAE F Ch.14/18 daily-range profile; verify edition
RANGE_FRAC = [.87,.92,.96,.99,1.0,.98,.93,.84,.71,.56,.39,.23,.11,.03,0,.03,.10,.21,.34,.47,.58,.68,.76,.82]

def psat_kpa(t): return 0.61094 * math.exp(17.625 * t / (t + 243.04))        # Magnus
def w_from_rh(db, rh, p=101.325):
    pv = rh / 100 * psat_kpa(db); return 0.62198 * pv / (p - pv)

def solar_geometry(lat, lon, tz, doy, hr_clock):
    B = math.radians(360 / 365 * (doy - 81)); eot = 9.87 * math.sin(2 * B) - 7.53 * math.cos(B) - 1.5 * math.sin(B)
    st = hr_clock + (lon - tz * 15) / 15 + eot / 60
    dec = math.radians(23.45 * math.sin(math.radians(360 / 365 * (284 + doy)))); ha = math.radians(15 * (st - 12)); la = math.radians(lat)
    cz = math.sin(la) * math.sin(dec) + math.cos(la) * math.cos(dec) * math.cos(ha)
    alt = math.asin(max(-1, min(1, cz)))
    az = math.atan2(math.sin(ha), math.cos(ha) * math.sin(la) - math.tan(dec) * math.cos(la)) + math.pi   # from north, clockwise
    return cz, alt, az

def hottel(cz, doy, elev_m, r=(0.95, 0.98, 1.02)):
    if cz <= 0.02: return 0.0, 0.0
    A = elev_m / 1000; r0, r1, rk = r
    a0 = r0 * (0.4237 - 0.00821 * (6 - A) ** 2); a1 = r1 * (0.5055 + 0.00595 * (6.5 - A) ** 2); k = rk * (0.2711 + 0.01858 * (2.5 - A) ** 2)
    tb = a0 + a1 * math.exp(-k / cz); td = 0.271 - 0.294 * tb
    G0 = 1367 * (1 + 0.033 * math.cos(math.radians(360 * doy / 365)))
    return G0 * tb, G0 * td * cz          # beam normal, diffuse horizontal

def surface_irr(bn, dh, cz, az_sun, beta_deg, az_surf, rho=0.2, mult=1.0):
    beta = math.radians(beta_deg); sz = math.sqrt(max(0, 1 - cz * cz))
    cos_t = cz * math.cos(beta) + sz * math.sin(beta) * math.cos(az_sun - math.radians(az_surf))
    beam = bn * max(0.0, cos_t); gh = bn * cz + dh
    return mult * (beam + dh * (1 + math.cos(beta)) / 2 + gh * rho * (1 - math.cos(beta)) / 2)

def compute(inp, solar_mult=1.0, internal_mult=1.0, vent_mult=1.0, ti_delta=0.0):
    loc, dc, ind = inp["location"], inp["design"], inp["indoor"]
    ti = ind["db"] + ti_delta; wi = w_from_rh(ti, ind["rh"]); ho = inp.get("ho", 17.0)
    hours = range(1, 25); nrooms = len(inp["rooms"]); H = {r["name"]: [] for r in inp["rooms"]}
    for h in hours:
        to = dc["db"] - dc["range"] * RANGE_FRAC[h - 1]
        cz, alt, azs = solar_geometry(loc["lat"], loc["lon"], loc["tz"], dc["doy"], h - 0.5)
        bn, dh = hottel(cz, dc["doy"], loc.get("elev_m", 0), tuple(dc.get("hottel_r", (0.95, 0.98, 1.02))))
        for r in inp["rooms"]:
            comp = dict(solar_glass=0.0, glass_cond=0.0, walls=0.0, roof=0.0, people=0.0, lighting=0.0, equipment=0.0)
            for w in r.get("windows", []):
                I = surface_irr(bn, dh, cz, azs, 90, w["azimuth"], mult=solar_mult) if cz > 0 else 0.0
                comp["solar_glass"] += w["area_m2"] * w["shgc"] * I; comp["glass_cond"] += w["area_m2"] * w["u"] * (to - ti)
            for w in r.get("walls", []):
                I = surface_irr(bn, dh, cz, azs, 90, w["azimuth"], mult=solar_mult) if cz > 0 else 0.0
                comp["walls"] += w["area_m2"] * w["u"] * (to + w.get("absorptance", 0.675) * I / ho - ti)
            if r.get("roof"):
                ro = r["roof"]; I = (bn * max(cz, 0) + dh) * solar_mult
                comp["roof"] += ro["area_m2"] * ro["u"] * (to + ro.get("absorptance", 0.675) * I / ho - 3.9 - ti)
            a = r["area_m2"]; comp["people"] = r.get("people", 0) * inp["gains"]["person_sensible_w"]
            comp["lighting"] = internal_mult * r.get("lighting_w_m2", inp["gains"].get("lighting_w_m2", 0)) * a
            comp["equipment"] = internal_mult * r.get("equipment_w_m2", 0) * a
            sens = sum(comp.values()); lat = r.get("people", 0) * inp["gains"]["person_latent_w"]
            H[r["name"]].append(dict(hour=h, to=to, sensible_w=sens, latent_w=lat, **comp))
    # ventilation: constant design load, worst of the listed outdoor conditions
    vent = {}
    for r in inp["rooms"]:
        v_ls = vent_mult * (inp["ventilation"]["l_s_person"] * r.get("people", 0) + inp["ventilation"]["l_s_m2"] * r["area_m2"]); best = None
        for c in inp["ventilation"]["conditions"]:
            ws = 1.2 * v_ls * (c["db"] - ti)      # W: ~1.2 W per (L/s.K)
            wl = 3010 * v_ls * (c["w_kg_kg"] - wi)
            tot = max(ws, 0) + max(wl, 0)
            if best is None or tot > best["total_w"]: best = dict(condition=c["name"], l_s=v_ls, sensible_w=max(ws, 0), latent_w=max(wl, 0), total_w=tot)
        vent[r["name"]] = best
    # coincident
    block = []
    for i in range(24):
        s = sum(H[n][i]["sensible_w"] for n in H); l = sum(H[n][i]["latent_w"] for n in H); block.append((s + l, i + 1, s, l))
    pk = max(block); pk_hr = pk[1]
    rooms_out = []
    for r in inp["rooms"]:
        n = r["name"]; own = max(H[n], key=lambda x: x["sensible_w"] + x["latent_w"]); at = H[n][pk_hr - 1]
        rooms_out.append(dict(name=n, area_m2=r["area_m2"], own_peak_hour=own["hour"], sensible_kw=(own["sensible_w"] + vent[n]["sensible_w"]) / 1000,
                              latent_kw=(own["latent_w"] + vent[n]["latent_w"]) / 1000, total_kw=(own["sensible_w"] + own["latent_w"] + vent[n]["total_w"]) / 1000,
                              at_coincident_hour_kw=(at["sensible_w"] + at["latent_w"] + vent[n]["total_w"]) / 1000, ventilation_kw=vent[n]["total_w"] / 1000, vent_condition=vent[n]["condition"],
                              components_at_own_peak_w={k: round(own[k], 1) for k in ("solar_glass", "glass_cond", "walls", "roof", "people", "lighting", "equipment")}))
    vt_s = sum(v["sensible_w"] for v in vent.values()); vt_l = sum(v["latent_w"] for v in vent.values())
    comp_sum = {k: sum(H[n][pk_hr - 1][k] for n in H) / 1000 for k in ("solar_glass", "glass_cond", "walls", "roof", "people", "lighting", "equipment")}
    bld = dict(peak_hour=pk_hr, space_sensible_kw=pk[2] / 1000, space_latent_kw=pk[3] / 1000, space_total_kw=pk[0] / 1000,
               vent_sensible_kw=vt_s / 1000, vent_latent_kw=vt_l / 1000, sensible_kw=(pk[2] + vt_s) / 1000, latent_kw=(pk[3] + vt_l) / 1000,
               total_kw=(pk[0] + vt_s + vt_l) / 1000, components_kw=comp_sum, sum_of_room_peaks_kw=sum(x["total_kw"] for x in rooms_out),
               hourly_space_total_kw=[round(b[0] / 1000, 3) for b in block])
    bld["total_tr"] = bld["total_kw"] / 3.517; bld["total_btuh"] = bld["total_kw"] * 3412.14
    area = sum(r["area_m2"] for r in inp["rooms"]); bld["w_per_m2_sanity_only"] = bld["total_kw"] * 1000 / area if area else None
    return dict(method="Steady-state hourly design day (Hottel clear-sky, sol-air). Not RTS / Heat Balance. No thermal storage.", status="preliminary",
                indoor=dict(db=ti, rh=ind["rh"], w_kg_kg=wi), rooms=rooms_out, building=bld)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("input"); ap.add_argument("-o", default="result.json"); ap.add_argument("--sensitivity", action="store_true"); a = ap.parse_args()
    inp = json.load(open(a.input, encoding="utf-8")); res = compute(inp)
    if a.sensitivity:
        base = res["building"]["total_kw"]; rows = []
        for label, kw in [("Solar irradiance -15 %", dict(solar_mult=0.85)), ("Solar irradiance +10 %", dict(solar_mult=1.10)),
                          ("Lighting + equipment -30 %", dict(internal_mult=0.7)), ("Lighting + equipment +30 %", dict(internal_mult=1.3)),
                          ("Ventilation air -30 %", dict(vent_mult=0.7)), ("Ventilation air +30 %", dict(vent_mult=1.3)),
                          ("Indoor setpoint +1 K", dict(ti_delta=1.0)), ("Indoor setpoint -1 K", dict(ti_delta=-1.0))]:
            t = compute(inp, **kw)["building"]["total_kw"]; rows.append(dict(case=label, total_kw=round(t, 2), delta_pct=round((t / base - 1) * 100, 1)))
        res["sensitivity"] = rows
    json.dump(res, open(a.o, "w"), indent=1)
    b = res["building"]; print(f"peak hour {b['peak_hour']}  sensible {b['sensible_kw']:.2f}  latent {b['latent_kw']:.2f}  total {b['total_kw']:.2f} kW = {b['total_tr']:.2f} TR   ({b['w_per_m2_sanity_only']:.0f} W/m2 sanity only)")

if __name__ == "__main__": main()
