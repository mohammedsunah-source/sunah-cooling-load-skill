# Calculation method

Components per room: walls, roof, glazing conduction, glazing solar, people (sensible+latent), lighting, equipment/plug loads (sensible and latent where justified), ventilation (sensible+latent), infiltration if applicable. Totals per room, apartment/zone, floor, building in kW, BTU/h, TR (1 TR = 3.517 kW = 12,000 BTU/h).

## Mandatory internal gains — ASHRAE basis

Internal gains are mandatory inputs, not optional add-ons. Research the applicable edition of ASHRAE Handbook—Fundamentals, Chapter 18 (nonresidential cooling loads: people, lighting, motors/appliances/equipment) and Chapter 19 where schedules/time variation are relevant. Record the exact edition, chapter, table/section, page or URL, category/activity and units. Do not invent table references.

- **People:** establish room design population/occupant density from project data and space use; determine activity and use the relevant ASHRAE sensible and latent heat rates separately in W/person. Keep the heat-gain population distinct from the ASHRAE 62.1 ventilation population unless they are demonstrably the same basis.
- **Lighting:** derive installed watts from luminaire schedules and fixture wattages. If unavailable, use a justified category-specific lighting power density from the applicable adopted energy code/ASHRAE 90.1 or other checked ASHRAE data, clearly distinguishing code allowance from installed load. Account for justified use/special-allowance and ballast/driver losses; treat lighting as predominantly sensible unless evidence says otherwise.
- **Equipment/plug loads/motors/appliances:** inventory each source from schedules, electrical drawings, specifications or nameplates. Determine actual input power, quantity, operating/load factor, diversity/coincidence, fraction of power released into the conditioned zone, heat rejection location and schedule. Nameplate watts are not automatically equal to room heat gain. Separate sensible and latent fractions only where justified by moisture/process data.
- Prevent double counting with lighting, people, ventilation, fan/pump heat, process loads and loads already included in another component. A verified absence may be zero; missing information must never be silently converted to zero.
- Document each input in `register` with value, unit, tag, source and use; document sources in `references`. If no defensible source/input exists, list the gap in the one missing-inputs message or label the explicit assumption and its effect.

The RTS engine supports backward-compatible constant inputs and hourly source-resolved profiles using `room.internal_gains`:

```json
{
  "internal_gains": {
    "people": {
      "count": 4,
      "schedule": [0,0,0,0,0,0,0,0,1,1,1,1,1,1,1,1,1,1,0.5,0,0,0,0,0],
      "sensible_w_per_person": 72,
      "latent_w_per_person": 45
    },
    "lighting": {
      "installed_w": 420,
      "schedule": [0,0,0,0,0,0,0,0,1,1,1,1,1,1,1,1,1,1,0.5,0,0,0,0,0],
      "radiant_fraction": 0.60
    },
    "equipment": [
      {
        "name": "Office computers",
        "input_w": 180,
        "quantity": 4,
        "schedule": [0,0,0,0,0,0,0,0,1,1,1,1,1,1,1,1,1,1,0.5,0,0,0,0,0],
        "heat_to_zone_fraction": 1.0,
        "sensible_fraction": 1.0,
        "radiant_fraction": 0.30
      }
    ]
  }
}
```

Schedule arrays contain exactly 24 hour-ending values. People `schedule` is an occupancy multiplier (0..1) applied to `count`; alternatively `occupants_by_hour` supplies actual hourly occupant counts. Lighting and equipment schedules are operating multipliers (0..1). Equipment heat released to the zone is `input_w × quantity × schedule × heat_to_zone_fraction`; the sensible share is controlled by `sensible_fraction`, and the balance is latent. Equipment sensible radiant heat is delayed through the room RTS using its `radiant_fraction`; the convective portion is immediate. People sensible, lighting and equipment gains are each processed through their radiant/convective split; people/equipment latent gains are added hourly and instantaneously.

Lighting may use `installed_w` or `power_density_w_m2`. Each equipment item must explicitly provide `input_w`, `heat_to_zone_fraction`, and `sensible_fraction`; the engine will not silently assume how much input becomes zone heat or latent heat. `quantity` defaults to 1 and `radiant_fraction` defaults to the documented engine default unless overridden. Equipment items may coexist with legacy `equipment_w_m2`; use one representation for the same physical load to avoid double counting. Legacy global/per-room fields remain supported as constant 24-hour profiles. The engine validates schedule length, numeric values, and fractions; malformed schedules fail closed.

Room output includes a peak-hour `internal_gains_peak_w` breakdown for people sensible/latent, lighting, and equipment sensible/latent. Building, floor and apartment coincident hourly totals now include time-varying internal latent gains. The current implementation is a 24-hour steady-periodic RTS design-day model, not an annual simulation; input schedules are not automatically inferred from generic occupancy assumptions.

Method honesty: RTS or Heat Balance may be named only if the full procedure (radiant/convective split, time series/weighting factors, hourly solar and temperature profiles) was executed. Otherwise state the method actually used and its limitation.

## Open weather-data acquisition

Fetch a local 24-hour historical ERA5 profile before running RTS:

```bash
python scripts/weather_fetch.py --lat 24.7136 --lon 46.6753 --date 2025-08-15 --timezone Asia/Riyadh -o weather_profile.json
```

Copy the complete JSON object from `weather_profile.json` into `design.weather_profile` in the RTS input. The engine consumes its 24 hourly dry-bulb temperatures and direct-normal/diffuse-horizontal irradiance instead of the sinusoidal dry-bulb curve and Hottel clear-sky solar model. The fetcher pins the Open-Meteo Archive API to ERA5 and records coordinates, date, timezone, URL, units and retrieval timestamp. It retains hourly RH/dew point for audit, but these do not replace the separate outdoor ventilation design condition in this engine.

Important distinction: this is a historical reanalysis day, not measured station data and not an ASHRAE/NOAA percentile design condition. Choose a representative hot design day or run a multi-day/percentile analysis before equipment selection. Do not mark the report final solely because weather was fetched. Unknown construction, glazing, infiltration, occupancy, lighting and equipment remain assumed/unverified and must retain their tags. If the profile is absent or incomplete, fail closed rather than silently substituting missing weather values.

## Primary engine: scripts/rts_engine.py
ASHRAE RTS (Fundamentals Ch.18) computed from first principles: (1) wall/roof heat gain from the 24 h sol-air profile through the periodic (harmonic) response of the actual layer stack with films; (2) per-room radiant time series from a periodic zone heat balance (adiabatic back surfaces, linearised radiation hr=5.13, hc=3.16, uniform radiant distribution, air at setpoint), sum = 1; (3) radiant/convective split (defaults people 0.70, lighting 0.67, equipment 0.30, conduction 0.63, solar 1.0, overridable via `radiant_fractions`); (4) outdoor air psychrometric at the worst listed condition; (5) aggregation to apartment, floor, building with coincident hours and `floor_multipliers`.
Declared simplifications: solar uses the same radiant series; floors/partitions/ceilings adiabatic mass; no ground contact; no infiltration; Hottel clear-sky solar unless `design.solar_series` [[beam_normal, diffuse_horizontal] x24] is supplied (then set `design.solar_basis`).

Input JSON: location{name,lat,lon,tz,elev_m}; design{db,range,doy,solar_basis?,solar_series?}; indoor{db,rh}; gains{person_sensible_w,person_latent_w,lighting_w_m2}; ventilation{l_s_person,l_s_m2,conditions[{name,db,wb|w_kg_kg}]}; constructions{name:{absorptance?,layers[{d,k,rho,cp}|{r}] outside->inside}}; rooms[{name,floor,apartment,plan_xy?[x,y in DXF units],area_m2,people,lighting_w_m2?,equipment_w_m2,windows[{area_m2,azimuth,u,shgc}],walls[{area_m2,azimuth,construction}],roof?{area_m2,construction},floor_construction,ceiling_construction,partitions_m2?,partition_construction?}]; floor_multipliers{floor:n}; code_limits?{wall_u,roof_u,glass_u,glass_shgc}; meta; register[{name,value,unit,tag,source,use}]; scope, assumptions, limitations, references. Azimuth: degrees clockwise from true north. Missing constructions are a missing input, never a default.

## Quick estimator: scripts/cooling_calc.py
Steady-state hourly estimate (no storage). For triage only; never the issued method.

## Rules
- No double counting (ventilation vs infiltration; lighting vs equipment).
- Airflow from sensible load with stated air conditions; never CFM from total load with a fixed factor.
- W/m2 ranges are review-only.
- True north must be known; window-to-room mapping inferred from geometry is an assumption.
