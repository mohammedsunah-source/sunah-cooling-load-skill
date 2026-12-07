"""BESTEST / ASHRAE 140 Case 600 (low mass) and 900 (high mass) run through rts_engine.
NOT a full Std 140 run: design-day RTS with Hottel clear-sky, not the Denver TMY3 annual simulation.
Infiltration (0.5 ACH) is added hourly outside the engine (engine ventilation is constant at the worst condition)."""
import json, sys, copy, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import rts_engine as E

def L(d, k, rho, cp): return {"d": d, "k": k, "rho": rho, "cp": cp}
WOOD = L(0.009, 0.14, 530, 900)
C = {
 "wall600": {"absorptance": 0.6, "layers": [WOOD, L(0.066, 0.04, 12, 840), L(0.012, 0.16, 950, 840)]},
 "roof600": {"absorptance": 0.6, "layers": [L(0.019, 0.14, 530, 900), L(0.1118, 0.04, 12, 840), L(0.010, 0.16, 950, 840)]},
 "floor600": {"layers": [L(0.025, 0.14, 650, 1200), L(1.003, 0.04, 10, 1400)]},
 "wall900": {"absorptance": 0.6, "layers": [WOOD, L(0.0615, 0.04, 10, 1400), L(0.100, 0.51, 1400, 1000)]},
 "floor900": {"layers": [L(0.080, 1.13, 1400, 1000), L(1.007, 0.04, 10, 1400)]},
}
def case(mass, doy, db=33.9, rng=13.9, shgc=0.789):
    w, f = ("wall600", "floor600") if mass == "low" else ("wall900", "floor900")
    A = 2.7
    return {"location": {"name": "Denver (BESTEST site)", "lat": 39.76, "lon": -104.86, "tz": -7, "elev_m": 1609},
     "design": {"db": db, "range": rng, "doy": doy}, "indoor": {"db": 27, "rh": 30},
     "gains": {"person_sensible_w": 0, "person_latent_w": 0, "lighting_w_m2": 0},
     "ventilation": {"l_s_person": 0, "l_s_m2": 0, "conditions": [{"name": "none", "db": 27, "wb": 15}]},
     "radiant_fractions": {"equipment": 0.6},
     "constructions": {**C, "ceil": C["roof600"] if mass == "low" else C["roof600"]},
     "rooms": [{"name": "Case " + ("600" if mass == "low" else "900"), "floor": "F1", "apartment": "Z", "area_m2": 48, "people": 0,
        "equipment_w_m2": 200 / 48,
        "windows": [{"area_m2": 12, "azimuth": 180, "u": 3.0, "shgc": shgc}],
        "walls": [{"area_m2": 8 * A - 12, "azimuth": 180, "construction": w}, {"area_m2": 8 * A, "azimuth": 0, "construction": w},
                  {"area_m2": 6 * A, "azimuth": 90, "construction": w}, {"area_m2": 6 * A, "azimuth": 270, "construction": w}],
        "roof": {"area_m2": 48, "construction": "roof600"}, "floor_construction": f, "ceiling_construction": "roof600"}],
     "floor_multipliers": {"F1": 1}}
def run(mass, doy, **kw):
    inp = case(mass, doy, **kw); res = E.compute(inp)
    d = inp["design"]; kinf = 1.2 * 1006 * 0.5 * 48 * A_H / 3600 if False else 1.2 * 1006 * (0.5 * 48 * 2.7 / 3600)
    tot = []
    for n in range(24):
        to = d["db"] - d["range"] * E.RANGE_FRAC[n]
        tot.append(res["building"]["hourly_total_kw"][n] + kinf * max(to - 27, 0) / 1000)
    pk = max(range(24), key=lambda n: tot[n]); return tot[pk], pk + 1, res
if __name__ == "__main__":
    for mass in ("low", "high"):
        best = None; rows = []
        for doy in range(120, 280, 10):
            p, h, r = run(mass, doy); rows.append((doy, round(p, 2), h))
            if best is None or p > best[0]: best = (p, doy, h)
        print(mass, "scan(doy,kW,hr):", rows); print(mass, "MAX", best)
