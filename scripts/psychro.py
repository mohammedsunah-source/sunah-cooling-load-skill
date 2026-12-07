#!/usr/bin/env python3
"""Psychrometrics, ASHRAE Fundamentals Ch.1 (SI). Hyland-Wexler saturation pressure over water (T>=0 C)."""
import math
def p_atm(elev_m): return 101.325 * (1 - 2.25577e-5 * elev_m) ** 5.2559
def psat(t_c):
    T = t_c + 273.15
    return math.exp(-5.8002206e3 / T + 1.3914993 - 4.8640239e-2 * T + 4.1764768e-5 * T ** 2 - 1.4452093e-8 * T ** 3 + 6.5459673 * math.log(T)) / 1000.0   # kPa
def w_from_pv(pv, p): return 0.621945 * pv / (p - pv)
def w_from_rh(db, rh, p=101.325): return w_from_pv(rh / 100.0 * psat(db), p)
def rh_from_w(db, w, p=101.325): pv = w * p / (0.621945 + w); return 100.0 * pv / psat(db)
def w_from_wb(db, wb, p=101.325):
    ws = w_from_pv(psat(wb), p)
    return ((2501 - 2.326 * wb) * ws - 1.006 * (db - wb)) / (2501 + 1.86 * db - 4.186 * wb)
def enthalpy(db, w): return 1.006 * db + w * (2501 + 1.86 * db)                       # kJ/kg dry air
def rho_da(db, w, p=101.325): return p * 1000 / (287.042 * (db + 273.15) * (1 + 1.607858 * w))   # kg/m3 of moist air (dry-air basis density per m3)
def dewpoint(w, p=101.325):
    pv = w * p / (0.621945 + w); lo, hi = -20.0, 60.0
    for _ in range(60):
        m = (lo + hi) / 2
        if psat(m) < pv: lo = m
        else: hi = m
    return (lo + hi) / 2
def outdoor_air_load(v_m3s, to, wo, ti, wi, p=101.325):
    """Sensible and latent W for outdoor air flow v (m3/s, at outdoor state). Positive = cooling load."""
    md = v_m3s * p * 1000 / (287.042 * (to + 273.15) * (1 + 1.607858 * wo)) * 1.0
    cp = 1006 + 1860 * wo; s = md * cp * (to - ti); l = md * (wo - wi) * 2501000
    return s, l
if __name__ == "__main__":   # self-check against ASHRAE tabulated values
    chk = [("psat(20C)=2.3392 kPa", psat(20), 2.3392, 0.002), ("psat(35C)=5.6280 kPa", psat(35), 5.628, 0.003),
           ("W(35C,40%RH) ~0.01413 (pv/p identity)", w_from_rh(35, 40), 0.01413, 0.0001), ("p(0 m)", p_atm(0), 101.325, 1e-6),
           ("p(1000 m) ~89.87", p_atm(1000), 89.87, 0.05), ("W(24C,50%)=0.00930", w_from_rh(24, 50), 0.0093, 0.0002),
           ("W(40C,wb25) ~0.01378 (Ch.1 Eq.33)", w_from_wb(40, 25), 0.01378, 0.0001)]
    bad = 0
    for n, v, e, tol in chk:
        ok = abs(v - e) <= (tol * e if e > 1 else tol)
        print(("OK  " if ok else "FAIL"), n, round(v, 5)); bad += not ok
    raise SystemExit(bad)
