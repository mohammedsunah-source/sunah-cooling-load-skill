#!/usr/bin/env python3
"""SUNAH RTS engine (stdlib). ASHRAE Radiant Time Series procedure (Fundamentals Ch.18), implemented from first principles:
 * conduction through walls/roofs: periodic (harmonic) response of the actual layer stack incl. films, driven by the 24 h sol-air profile;
 * radiant time series of each room: computed per room from a periodic zone heat balance (adiabatic back surfaces, linearised radiation,
   radiant gain spread uniformly by area, room air held at setpoint). Sum of the series = 1 (checked);
 * heat gains split into radiant/convective parts; radiant part delayed by the room series; convective part instantaneous;
 * outdoor air handled instantaneously with psychrometrics; latent gains instantaneous.
Simplifications to declare in reports: Hottel clear-sky solar (unless measured data supplied), solar gains use the same radiant series
(no separate solar RTS), partitions/floor/ceiling modelled as adiabatic mass, no ground contact, no infiltration unless supplied.
Usage: rts_engine.py input.json -o result.json [--sensitivity]   (schema: references/calculation-method.md)"""
import json, math, cmath, argparse, os, sys
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cooling_calc import solar_geometry, hottel, surface_irr, RANGE_FRAC
import psychro as ps

HI, HC, HR, HO = 8.29, 3.16, 5.13, 17.0          # W/m2K interior total/conv/rad film; exterior film
DEFAULT_FR = dict(people=0.70, lighting=0.67, equipment=0.30, conduction=0.63, solar=1.0)
COMPS = ("solar_glass", "glass_cond", "walls", "roof", "people", "lighting", "equipment")
OMEGA = lambda k: 2 * math.pi * k / 86400.0

def mm(a, b): return [[a[0][0]*b[0][0]+a[0][1]*b[1][0], a[0][0]*b[0][1]+a[0][1]*b[1][1]], [a[1][0]*b[0][0]+a[1][1]*b[1][0], a[1][0]*b[0][1]+a[1][1]*b[1][1]]]
def film(r): return [[1, r], [0, 1]]
def layer_matrix(L, w):
    if "r" in L: return film(L["r"])
    d, k, rc = L["d"], L["k"], L["rho"] * L["cp"]
    if w == 0 or rc == 0: return film(d / k)
    lam = cmath.sqrt(1j * w * rc / k); g = lam * d
    return [[cmath.cosh(g), cmath.sinh(g) / (k * lam)], [k * lam * cmath.sinh(g), cmath.cosh(g)]]
def stack(layers, w):
    M = [[1, 0], [0, 1]]
    for L in layers: M = mm(M, layer_matrix(L, w))
    return M
def u_value(layers):
    M = mm(mm(film(1 / HO), stack(layers, 0)), film(1 / HI)); return 1 / M[0][1].real if isinstance(M[0][1], complex) else 1 / M[0][1]
def wall_response(layers, k):                      # heat into room per K of sol-air minus room air, harmonic k
    w = OMEGA(k); M = mm(mm(film(1 / HO), stack(layers, w)), film(1 / HI)); return 1 / M[0][1]
def admittance(layers_out_to_in, k):               # adiabatic back, layers ordered inside->outside
    w = OMEGA(k); M = stack(list(reversed(layers_out_to_in)), w); return M[1][0] / M[0][0]

def zone_surfaces(r, C):
    s = []
    def add(a, cons): 
        if a and a > 0: s.append((a, C[cons]["layers"]))
    for w in r.get("walls", []): add(w["area_m2"], w["construction"])
    if r.get("roof"): add(r["roof"]["area_m2"], r["roof"]["construction"])
    else: add(r["area_m2"], r["ceiling_construction"])
    add(r["area_m2"], r["floor_construction"])
    if r.get("partitions_m2"): add(r["partitions_m2"], r["partition_construction"])
    glass = sum(w["area_m2"] for w in r.get("windows", []))
    return s, glass
def radiant_series(r, C):
    surf, glass = zone_surfaces(r, C); A = sum(a for a, _ in surf) + glass; H = {0: 1.0 + 0j}
    for k in range(1, 13):
        ds = [(a, admittance(l, k) + HC + HR) for a, l in surf] + ([(glass, HC + HR)] if glass else [])
        sw = sum(a / A / d for a, d in ds); th = (sum(a / A / d for a, d in ds) / A) / (1 - HR * sw)   # qr=1/A
        H[k] = sum(a * HC * ((1 / A + HR * th) / d) for a, d in ds)
    for k in range(13, 24): H[k] = H[24 - k].conjugate()
    r_n = [(sum(H[k] * cmath.exp(2j * math.pi * k * n / 24) for k in range(24)) / 24).real for n in range(24)]
    return H, r_n

def dft(x): return [sum(x[n] * cmath.exp(-2j * math.pi * k * n / 24) for n in range(24)) / 24 for k in range(24)]
def idft(X): return [sum(X[k] * cmath.exp(2j * math.pi * k * n / 24) for k in range(24)).real for n in range(24)]
def apply(x, F):                                    # F: dict k->complex (k=0..23)
    X = dft(x); return idft([X[k] * F[k] for k in range(24)])
def harm(f):                                        # build full 24-harmonic response from f(k) for k=0..12
    F = {k: f(k) for k in range(13)}
    for k in range(13, 24): F[k] = F[24 - k].conjugate()
    return F

def angular_factor(theta_deg):
    """Generic beam SHGC(theta)/SHGC(0) for clear double glazing: 1-(theta/90)^5 (Assumed; replace with manufacturer/Window data)."""
    return max(0.0, 1.0 - (min(theta_deg, 90.0) / 90.0) ** 5)



def _profile(values, label, default=1.0, upper=None):
    if values is None: return [float(default)] * 24
    if not isinstance(values, list) or len(values) != 24: raise ValueError(f"{label} must contain exactly 24 hourly values")
    out=[]
    for i,v in enumerate(values):
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or v<0 or (upper is not None and v>upper): raise ValueError(f"{label}[{i}] is outside the allowed numeric range")
        out.append(float(v))
    return out

def internal_gain_profiles(room, gains, radiant_fractions, internal_mult=1.0):
    """Source-resolved 24-hour internal gains; legacy scalar inputs remain supported."""
    ig=room.get("internal_gains",{}) or {}
    if not isinstance(ig,dict): raise ValueError(f"{room.get('name','Room')}: internal_gains must be an object")
    pc=ig.get("people",{}) or {}; lc=ig.get("lighting",{}) or {}
    if not isinstance(pc,dict) or not isinstance(lc,dict): raise ValueError("internal_gains.people/lighting must be objects")
    count=pc.get("count",room.get("people",0))
    if isinstance(count,bool) or not isinstance(count,(int,float)) or not math.isfinite(count) or count<0: raise ValueError("people count must be finite and non-negative")
    occupants=_profile(pc["occupants_by_hour"],"people.occupants_by_hour") if "occupants_by_hour" in pc else [count*x for x in _profile(pc.get("schedule"),"people.schedule",upper=1.0)]
    psen=pc.get("sensible_w_per_person",gains["person_sensible_w"]); plat=pc.get("latent_w_per_person",gains["person_latent_w"])
    for name,v in (("sensible_w_per_person",psen),("latent_w_per_person",plat)):
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or v<0: raise ValueError(f"people.{name} must be finite and non-negative")
    people_s=[n*psen for n in occupants]; people_l=[n*plat for n in occupants]
    people_basis = "occupants_by_hour" if "occupants_by_hour" in pc else ("hourly_schedule" if "schedule" in pc else "constant_full_day_assumption")
    legacy_lpd=room.get("lighting_w_m2",gains.get("lighting_w_m2",0))
    if "installed_w" in lc:
        light_w=lc["installed_w"]
    else:
        lpd=lc.get("power_density_w_m2",legacy_lpd)
        if isinstance(lpd,bool) or not isinstance(lpd,(int,float)) or not math.isfinite(lpd) or lpd<0: raise ValueError("lighting power density must be finite and non-negative")
        light_w=lpd*room["area_m2"]
    if isinstance(light_w,bool) or not isinstance(light_w,(int,float)) or not math.isfinite(light_w) or light_w<0: raise ValueError("lighting installed watts must be finite and non-negative")
    light_schedule=_profile(lc.get("schedule"),"lighting.schedule",upper=1.0)
    lighting=[light_w*x*internal_mult for x in light_schedule]
    lighting_basis = "hourly_schedule" if "schedule" in lc else "constant_full_day_assumption"
    light_rf=lc.get("radiant_fraction",radiant_fractions["lighting"])
    if isinstance(light_rf,bool) or not isinstance(light_rf,(int,float)) or not 0<=light_rf<=1: raise ValueError("lighting radiant_fraction must be 0..1")
    eq_s=[0.0]*24; eq_l=[0.0]*24; eq_r=[0.0]*24; equipment_basis=[]
    items=ig.get("equipment",[])
    if not isinstance(items,list): raise ValueError("internal_gains.equipment must be an array")
    for i,item in enumerate(items):
        if not isinstance(item,dict): raise ValueError(f"equipment[{i}] must be an object")
        for required in ("input_w", "heat_to_zone_fraction", "sensible_fraction"):
            if required not in item: raise ValueError(f"equipment[{i}].{required} is required; do not assume it")
        watts=item.get("input_w"); qty=item.get("quantity",1); zone=item["heat_to_zone_fraction"]; sf=item["sensible_fraction"]; rf=item.get("radiant_fraction",radiant_fractions["equipment"])
        for k,v in (("input_w",watts),("quantity",qty)):
            if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or v<0: raise ValueError(f"equipment[{i}].{k} must be finite and non-negative")
        for k,v in (("heat_to_zone_fraction",zone),("sensible_fraction",sf),("radiant_fraction",rf)):
            if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not 0<=v<=1: raise ValueError(f"equipment[{i}].{k} must be 0..1")
        sched=_profile(item.get("schedule"),f"equipment[{i}].schedule",upper=1.0); equipment_basis.append("hourly_schedule" if "schedule" in item else "constant_full_day_assumption"); base=watts*qty*zone*internal_mult
        for h,f in enumerate(sched):
            q=base*f; sensible=q*sf; eq_s[h]+=sensible; eq_l[h]+=q-sensible; eq_r[h]+=sensible*rf
    legacy=room.get("equipment_w_m2",0)
    if isinstance(legacy,bool) or not isinstance(legacy,(int,float)) or not math.isfinite(legacy) or legacy<0: raise ValueError("equipment_w_m2 must be finite and non-negative")
    for h in range(24):
        q=legacy*room["area_m2"]*internal_mult; eq_s[h]+=q; eq_r[h]+=q*radiant_fractions["equipment"]
    aggregate=ig.get("aggregate_residential",{}) or {}
    if not isinstance(aggregate,dict): raise ValueError("internal_gains.aggregate_residential must be an object")
    agg_s=[0.0]*24; agg_l=[0.0]*24; agg_r=[0.0]*24
    if aggregate:
        for key in ("sensible_w","latent_w","schedule","radiant_fraction"):
            if key not in aggregate: raise ValueError(f"aggregate_residential.{key} is required")
        for key in ("sensible_w","latent_w","radiant_fraction"):
            v=aggregate[key]
            if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or v<0 or (key=="radiant_fraction" and v>1):
                raise ValueError(f"aggregate_residential.{key} is outside the allowed range")
        sched=_profile(aggregate["schedule"],"aggregate_residential.schedule",upper=1.0)
        rf=aggregate["radiant_fraction"]
        for h,factor in enumerate(sched):
            agg_s[h]=aggregate["sensible_w"]*factor*internal_mult
            agg_l[h]=aggregate["latent_w"]*factor*internal_mult
            agg_r[h]=agg_s[h]*rf
    return dict(occupants=occupants,people_sensible=people_s,people_latent=people_l,lighting=lighting,lighting_radiant_fraction=light_rf,
                equipment_sensible=eq_s,equipment_latent=eq_l,equipment_radiant_w=eq_r,aggregate_sensible=agg_s,aggregate_latent=agg_l,aggregate_radiant_w=agg_r,
                internal_latent=[people_l[h]+eq_l[h]+agg_l[h] for h in range(24)],
                schedule_basis=dict(people=people_basis,lighting=lighting_basis,equipment=equipment_basis or (["legacy_constant_full_day"] if legacy > 0 else []),
                                    aggregate_residential=("explicit_24_hour_profile" if aggregate else [])))

def compute(inp, solar_mult=1.0, internal_mult=1.0, vent_mult=1.0, ti_delta=0.0):
    loc, dc, ind, C = inp["location"], inp["design"], inp["indoor"], inp["constructions"]
    fr = {**DEFAULT_FR, **inp.get("radiant_fractions", {})}; g = inp["gains"]
    p = ps.p_atm(loc.get("elev_m", 0)); ti = ind["db"] + ti_delta; wi = ps.w_from_rh(ti, ind["rh"], p)
    # Outdoor dry-bulb and solar series. A weather_profile is supplied by
    # scripts/weather_fetch.py and contains local hour-ending records.
    to, sol = [], []
    weather = dc.get("weather_profile")
    solar_doy = dc["doy"]
    if weather:
        hourly = weather.get("hourly", {})
        source = weather.get("weather_source", {})
        if source.get("date"):
            solar_doy = datetime.strptime(source["date"], "%Y-%m-%d").timetuple().tm_yday
        for key, actual in (("latitude", loc["lat"]), ("longitude", loc["lon"])):
            requested_key = "requested_" + key
            source_value = source.get(requested_key, source.get(key))
            # ERA5 is a 0.25-degree grid: returned cell centre may differ from project point.
            if source_value is not None and abs(float(source_value) - float(actual)) > 0.08:
                raise ValueError(f"Weather profile {key} does not match project location (requested point tolerance 0.08 degree)")
        tseries = hourly.get("dry_bulb_c")
        if not isinstance(tseries, list) or len(tseries) != 24 or any(not isinstance(x,(int,float)) or not math.isfinite(x) for x in tseries):
            raise ValueError("design.weather_profile.hourly.dry_bulb_c must contain 24 numeric values")
        if "beam_normal_w_m2" not in hourly or "diffuse_horizontal_w_m2" not in hourly:
            raise ValueError("Weather profile must include beam_normal_w_m2 and diffuse_horizontal_w_m2")
        bseries, dseries = hourly["beam_normal_w_m2"], hourly["diffuse_horizontal_w_m2"]
        if len(bseries) != 24 or len(dseries) != 24 or any(not isinstance(x,(int,float)) or not math.isfinite(x) or x < 0 for x in bseries+dseries):
            raise ValueError("Weather solar series must contain 24 non-negative numeric values")
    for h in range(1, 25):
        to.append(float(weather["hourly"]["dry_bulb_c"][h-1]) if weather else dc["db"] - dc["range"] * RANGE_FRAC[h - 1])
        cz, alt, azs = solar_geometry(loc["lat"], loc["lon"], loc["tz"], solar_doy, h - 0.5)
        if weather:
            bn, dh = float(weather["hourly"]["beam_normal_w_m2"][h-1]), float(weather["hourly"]["diffuse_horizontal_w_m2"][h-1])
        else:
            bn, dh = hottel(cz, dc["doy"], loc.get("elev_m", 0), tuple(dc.get("hottel_r", (0.95, 0.98, 1.02)))) if "solar_series" not in dc else (0, 0)
        sol.append((cz, azs, bn, dh))
    if "solar_series" in dc:
        for i, (bn, dh) in enumerate(dc["solar_series"]): sol[i] = (sol[i][0], sol[i][1], bn, dh)
    ven = inp["ventilation"]; rooms_out = []; Hcache = {}
    for r in inp["rooms"]:
        key = json.dumps([r.get("walls"), r.get("roof"), r["area_m2"], r.get("ceiling_construction"), r["floor_construction"], r.get("partitions_m2"), r.get("windows")], sort_keys=True)
        if key not in Hcache: Hcache[key] = radiant_series(r, C)
        H, rts = Hcache[key]; F_rad = {k: H[k] for k in range(24)}
        gain = {c: [0.0] * 24 for c in COMPS}
        igp = internal_gain_profiles(r, g, fr, internal_mult)
        for n in range(24):
            cz, azs, bn, dh = sol[n]
            for w in r.get("windows", []):
                I = surface_irr(bn, dh, cz, azs, 90, w["azimuth"], mult=solar_mult) if cz > 0 else 0.0
                if dc.get("shgc_angular") and cz > 0:          # opt-in: beam SHGC falls with incidence angle (generic clear-glass curve, Assumed)
                    I0 = surface_irr(0, dh, cz, azs, 90, w["azimuth"], mult=solar_mult); Ib = I - I0
                    sz = math.sqrt(max(0, 1 - cz * cz)); ct = max(0.0, min(1.0, sz * math.cos(azs - math.radians(w["azimuth"]))))
                    I = I0 + Ib * angular_factor(math.degrees(math.acos(ct)))
                gain["solar_glass"][n] += w["area_m2"] * w["shgc"] * I; gain["glass_cond"][n] += w["area_m2"] * w["u"] * (to[n] - ti)
            gain["people"][n] = igp["people_sensible"][n]
            gain["lighting"][n] = igp["lighting"][n]
            gain["equipment"][n] = igp["equipment_sensible"][n] + igp["aggregate_sensible"][n]
        for kind, items in (("walls", r.get("walls", [])), ("roof", [r["roof"]] if r.get("roof") else [])):
            for w in items:
                lay = C[w["construction"]]["layers"]; alpha = C[w["construction"]].get("absorptance", 0.675)
                tsa = []
                for n in range(24):
                    cz, azs, bn, dh = sol[n]
                    if kind == "walls": I = surface_irr(bn, dh, cz, azs, 90, w["azimuth"], mult=solar_mult) if cz > 0 else 0.0; lw = 0.0
                    else: I = (bn * max(cz, 0) + dh) * solar_mult; lw = 3.9
                    tsa.append(to[n] + alpha * I / HO - lw - ti)
                F = harm(lambda k: wall_response(lay, k)); q = apply(tsa, F)
                for n in range(24): gain[kind][n] += w["area_m2"] * q[n]
        load = {}; fracs = dict(solar_glass=fr["solar"], glass_cond=fr["conduction"], walls=fr["conduction"], roof=fr["conduction"], people=fr["people"], lighting=igp["lighting_radiant_fraction"], equipment=fr["equipment"])
        for c in COMPS:
            rad = apply([x * fracs[c] for x in gain[c]], F_rad); load[c] = [gain[c][n] * (1 - fracs[c]) + rad[n] for n in range(24)]
        # Explicit per-equipment radiant fractions may differ from the legacy equipment default.
        rad_eq = apply([igp["equipment_radiant_w"][n] + igp["aggregate_radiant_w"][n] for n in range(24)], F_rad)
        load["equipment"] = [gain["equipment"][n] - igp["equipment_radiant_w"][n] - igp["aggregate_radiant_w"][n] + rad_eq[n] for n in range(24)]
        sens = [sum(load[c][n] for c in COMPS) for n in range(24)]
        # ventilation (worst of listed conditions), instantaneous & constant
        v = vent_mult * (ven["l_s_person"] * r.get("people", 0) + ven["l_s_m2"] * r["area_m2"]) / 1000.0; best = None
        for c in ven["conditions"]:
            wo = c["w_kg_kg"] if "w_kg_kg" in c else ps.w_from_wb(c["db"], c["wb"], p)
            s, l = ps.outdoor_air_load(v, c["db"], wo, ti, wi, p); s, l = max(s, 0), max(l, 0)
            if best is None or s + l > best["total_w"]: best = dict(condition=c["name"], l_s=v * 1000, w_o=wo, sensible_w=s, latent_w=l, total_w=s + l)
        rooms_out.append(dict(name=r["name"], floor=r.get("floor", "F1"), apartment=r.get("apartment", "-"), area_m2=r["area_m2"], people=r.get("people", 0),
                              gain_w=gain, load_w=load, sens_hourly_w=sens, latent_hourly_w=igp["internal_latent"], internal_profiles=igp, vent=best, rts=rts, rts_sum=sum(rts), rts_first=rts[:6]))
    # ---- aggregation ----
    def agg(items, mult=1):
        s = [sum(x["sens_hourly_w"][n] for x in items) * mult for n in range(24)]
        lat = [sum(x["latent_hourly_w"][n] for x in items) * mult for n in range(24)]; vs = sum(x["vent"]["sensible_w"] for x in items) * mult; vl = sum(x["vent"]["latent_w"] for x in items) * mult
        tot = [s[n] + lat[n] + vs + vl for n in range(24)]; pk = max(range(24), key=lambda n: tot[n])
        comp = {c: sum(x["load_w"][c][pk] for x in items) * mult / 1000 for c in COMPS}
        return dict(peak_hour=pk + 1, sensible_kw=(s[pk] + vs) / 1000, latent_kw=(lat[pk] + vl) / 1000, total_kw=tot[pk] / 1000, vent_kw=(vs + vl) / 1000,
                    components_kw=comp, hourly_total_kw=[round(t / 1000, 3) for t in tot], area_m2=sum(x["area_m2"] for x in items) * mult,
                    sum_of_member_peaks_kw=None)
    rooms = []
    for x in rooms_out:
        a = agg([x]); hpk = a["peak_hour"] - 1
        rooms.append(dict(name=x["name"], floor=x["floor"], apartment=x["apartment"], area_m2=x["area_m2"], sensible_kw=a["sensible_kw"], latent_kw=a["latent_kw"], total_kw=a["total_kw"],
                                        peak_hour=a["peak_hour"], vent_kw=a["vent_kw"], vent_condition=x["vent"]["condition"], vent_l_s=x["vent"]["l_s"], components_kw=a["components_kw"],
                                        internal_gains_peak_w=dict(people_sensible=x["internal_profiles"]["people_sensible"][hpk], people_latent=x["internal_profiles"]["people_latent"][hpk], lighting=x["internal_profiles"]["lighting"][hpk], equipment_sensible=x["internal_profiles"]["equipment_sensible"][hpk], equipment_latent=x["internal_profiles"]["equipment_latent"][hpk], aggregate_residential_sensible=x["internal_profiles"]["aggregate_sensible"][hpk], aggregate_residential_latent=x["internal_profiles"]["aggregate_latent"][hpk]),
                                        internal_gains_hourly_w=dict(people_sensible=x["internal_profiles"]["people_sensible"], people_latent=x["internal_profiles"]["people_latent"], lighting=x["internal_profiles"]["lighting"], equipment_sensible=x["internal_profiles"]["equipment_sensible"], equipment_latent=x["internal_profiles"]["equipment_latent"], aggregate_residential_sensible=x["internal_profiles"]["aggregate_sensible"], aggregate_residential_latent=x["internal_profiles"]["aggregate_latent"]),
                                        internal_schedule_basis=x["internal_profiles"]["schedule_basis"],
                                        rts_sum=x["rts_sum"], rts_first6=[round(v, 4) for v in x["rts_first"]], gain_peak_w={c: round(x["gain_w"][c][hpk], 1) for c in COMPS}))
    apts = {}
    for x in rooms_out: apts.setdefault((x["floor"], x["apartment"]), []).append(x)
    apartments = []
    for (fl, ap), it in apts.items():
        a = agg(it); a.update(name=ap, floor=fl, sum_of_member_peaks_kw=sum(r_["total_kw"] for r_ in rooms if r_["floor"] == fl and r_["apartment"] == ap)); apartments.append(a)
    fl_names = []
    for x in rooms_out:
        if x["floor"] not in fl_names: fl_names.append(x["floor"])
    floors = []; mult = inp.get("floor_multipliers", {})
    for fl in fl_names:
        it = [x for x in rooms_out if x["floor"] == fl]; a = agg(it); a.update(name=fl, multiplier=mult.get(fl, 1), sum_of_member_peaks_kw=sum(r_["total_kw"] for r_ in rooms if r_["floor"] == fl)); floors.append(a)
    # building = floors x multiplier, hourly coincident
    tot = [sum(f["hourly_total_kw"][n] * f["multiplier"] for f in floors) for n in range(24)]; pk = max(range(24), key=lambda n: tot[n])
    bsum = lambda key: sum(f[key] * f["multiplier"] for f in floors)
    # floor values are at each floor's own peak hour; re-evaluate at building peak hour
    sens_b = lat_b = 0.0; comp_b = {c: 0.0 for c in COMPS}
    ig_keys = ("people_sensible", "people_latent", "lighting", "equipment_sensible", "equipment_latent")
    ig_b = dict((key, 0.0) for key in ig_keys)
    ig_hourly = dict((key, [0.0] * 24) for key in ig_keys)
    for f in floors:
        it = [x for x in rooms_out if x["floor"] == f["name"]]; m = f["multiplier"]
        sens_b += (sum(x["sens_hourly_w"][pk] + x["vent"]["sensible_w"] for x in it)) * m / 1000
        lat_b += (sum(x["latent_hourly_w"][pk] + x["vent"]["latent_w"] for x in it)) * m / 1000
        for c in COMPS: comp_b[c] += sum(x["load_w"][c][pk] for x in it) * m / 1000
        for x in it:
            ip = x["internal_profiles"]
            for key in ig_keys:
                series = ip[key]
                ig_b[key] += series[pk] * m / 1000
                for h in range(24): ig_hourly[key][h] += series[h] * m / 1000
    building = dict(peak_hour=pk + 1, sensible_kw=sens_b, latent_kw=lat_b, total_kw=sens_b + lat_b, components_kw=comp_b, internal_gains_kw=ig_b, internal_gains_hourly_kw=ig_hourly, hourly_total_kw=[round(t, 3) for t in tot],
                    sum_of_floor_peaks_kw=bsum("total_kw"), area_m2=bsum("area_m2"), floors=sum(f["multiplier"] for f in floors))
    building["total_tr"] = building["total_kw"] / 3.517; building["total_btuh"] = building["total_kw"] * 3412.14
    building["w_per_m2_sanity_only"] = building["total_kw"] * 1000 / building["area_m2"] if building["area_m2"] else None
    solar_basis = dc.get("solar_basis", "open_model" if "solar_series" not in dc and not weather else ("open_meteo_era5" if weather else "supplied_series"))
    basis = dc.get("design_basis", {})
    if not isinstance(basis, dict): basis = {}
    refs_complete = all(isinstance(basis.get(k), str) and basis.get(k).strip() for k in ("weather_reference", "code_reference", "standard_reference"))
    weather_source = weather.get("weather_source", {}) if isinstance(weather, dict) else {}
    weather_class = str(weather_source.get("classification", "")).lower()
    historical_reanalysis = bool(weather) and (
        "reanalysis" in weather_class or "historical" in weather_class or
        "era5" in str(weather_source.get("dataset", "")).lower()
    )
    design_weather = basis.get("weather_classification") == "design_percentile"
    solar_reference = isinstance(basis.get("solar_reference"), str) and bool(basis.get("solar_reference").strip())
    solar_design = solar_basis != "open_model" or (basis.get("solar_classification") == "standard_clear_sky" and solar_reference)
    basis_complete = refs_complete and design_weather and solar_design
    if historical_reanalysis:
        status = "weather_based"
    elif basis_complete:
        status = "final"
    else:
        status = "preliminary"
    return dict(method="ASHRAE Radiant Time Series procedure computed from layer properties (periodic response factors + zone heat-balance radiant series). Hourly design day.",
                status=status, design_basis=basis if basis_complete else None, solar_basis=solar_basis, weather_classification=("historical_reanalysis" if historical_reanalysis else ("design_percentile" if design_weather else "unverified")),
                weather_source=(weather.get("weather_source") if weather else None),
                outdoor_dry_bulb_hourly_c=to,
                defaults_used=dict(radiant_fractions=fr, film_coeffs=dict(hi=HI, hc=HC, hr=HR, ho=HO)),
                indoor=dict(db=ti, rh=ind["rh"], w_kg_kg=wi, pressure_kpa=p), rooms=rooms, apartments=apartments, floors=floors, building=building,
                u_values={n: round(u_value(c["layers"]), 3) for n, c in C.items()})

SENS = [("Solar irradiance -15 %", dict(solar_mult=0.85)), ("Solar irradiance +10 %", dict(solar_mult=1.10)), ("Lighting + equipment -30 %", dict(internal_mult=0.7)),
        ("Lighting + equipment +30 %", dict(internal_mult=1.3)), ("Ventilation air -30 %", dict(vent_mult=0.7)), ("Ventilation air +30 %", dict(vent_mult=1.3)),
        ("Indoor setpoint +1 K", dict(ti_delta=1.0)), ("Indoor setpoint -1 K", dict(ti_delta=-1.0))]
def sensitivity(inp, base):
    return [dict(case=l, total_kw=round(compute(inp, **kw)["building"]["total_kw"], 2), delta_pct=round((compute(inp, **kw)["building"]["total_kw"] / base - 1) * 100, 1)) for l, kw in SENS]

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("input"); ap.add_argument("-o", default="result.json"); ap.add_argument("--sensitivity", action="store_true"); a = ap.parse_args()
    inp = json.load(open(a.input, encoding="utf-8")); res = compute(inp)
    if a.sensitivity: res["sensitivity"] = sensitivity(inp, res["building"]["total_kw"])
    json.dump(res, open(a.o, "w"), indent=1); b = res["building"]
    print(f"RTS | status {res['status']} | peak hour {b['peak_hour']} | sensible {b['sensible_kw']:.2f} latent {b['latent_kw']:.2f} total {b['total_kw']:.2f} kW = {b['total_tr']:.2f} TR | {b['w_per_m2_sanity_only']:.0f} W/m2 (sanity only)")
if __name__ == "__main__": main()
