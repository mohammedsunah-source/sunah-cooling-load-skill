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

## Default assumptions when project data are omitted (mandatory policy)

Do not stop a cooling-load study merely because the drawings omit envelope build-ups, window product ratings, occupant count, lighting or ordinary residential appliance gains. Use the applicable adopted code/ASHRAE default, cite it, tag it as Code-Based or Standard-Based, and issue the load under that documented design basis. A sourced default is a valid calculation input; it is not a statement that the installed building matches it.

### SBC 602 low-rise residential envelope — Zone 1 example
For a Saudi residential building within SBC 602 scope (three floors or less), consult the adopted edition and Table 5.2. The 2024 code's official scope is published by the Saudi Building Code Center. The SBC residential technical guide's Table 5.2 excerpt for Zone 1 identifies the conditioned-envelope design targets used in this workflow: roof Umax 0.272 W/m²·K (minimum continuous insulation R-3.54 m²·K/W); above-grade mass wall Umax 0.403 W/m²·K (R-2.36 m²·K/W); vertical glazing 0–25% of gross wall Umax 2.668 W/m²·K and SHGCmax 0.25. For higher window-to-wall ratios use the applicable stricter row (Umax 2.38 for >25–50%, 1.87 for >50–100%; SHGC 0.25). Source: Saudi Building Code residential technical guide, SBC 602 Table 5.2, Zone 1, pp. 173–174; verify the adopted code edition and exact assembly category for the project.

These are assembly performance limits, not physical layer data. Preserve layers that are actually shown in the drawing. For the RTS conduction model, represent the remaining code-required resistance as an equivalent continuous-insulation layer using a cited conductivity; record its thickness as a modelling equivalent, not a product specification. Never claim the code Umax proves the as-built U-value.

### Executable aggregate residential internal-gain fallback

The standards resolver supports the ASHRAE Fundamentals 2025 Chapter 17 aggregate residential peak equations:
- Sensible: q_ig,s = 136 + 2.2 A_cf + 22 N_oc W
- Latent: q_ig,l = 20 + 0.22 A_cf + 12 N_oc W

Enable only with `design.standard_defaults.residential_internal_gains.basis = ASHRAE_FUNDAMENTALS_2025_CH17_AGGREGATE`, an explicit integer `occupants`, explicit room-name `allocation_weights` summing to 1.0, and a 24-hour `schedule` of 0..1 factors. The resolver computes the building aggregate using conditioned floor area, allocates it using the supplied weights, and records both sensible and latent totals as Standard-Based. The hourly schedule and allocation are modelling inputs, not values supplied by the equation; they must be reviewed and cited separately. The default radiant fraction is 0.30 unless overridden and is an explicit modelling assumption.

This aggregate fallback is mutually exclusive with separately modelled people, lighting, and equipment gains to prevent double counting. The engine applies sensible gains through the room RTS (radiant/convective split) and latent gains instantaneously. It does not infer a people/lighting/appliance breakdown from the aggregate equation. The equation is a typical residential peak estimate, not an annual hourly profile or universal international schedule.

Example configuration:
```json
"residential_internal_gains": {
  "basis": "ASHRAE_FUNDAMENTALS_2025_CH17_AGGREGATE",
  "occupants": 4,
  "allocation_weights": {"Living": 0.7, "Kitchen": 0.3},
  "schedule": [0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0]
}
```

### Residential internal gains
Use ASHRAE Handbook—Fundamentals 2025, Chapter 17, for typical residential load defaults. If occupant count is not available, estimate Noc = Nbr + 1 (number of bedrooms plus one). Chapter 17 gives aggregate peak residential internal sensible and latent cooling-load estimates (SI):

- q_ig,s = 136 + 2.2 A_cf + 22 N_oc W
- q_ig,l = 20 + 0.22 A_cf + 12 N_oc W

where A_cf is conditioned floor area in m² and N_oc is the estimated occupant count. The chapter explains these coefficients derive from Building America (2004) typical U.S. home load profiles evaluated at 4 pm; treat them as a documented residential fallback, not a universal international schedule. Allocate the building aggregate to kitchen/living spaces as directed by Chapter 17. Do not invent a people/lighting/equipment split from this aggregate formula. If the project needs detailed room-by-room source separation, use the Handbook's people activity data, code-based lighting power allowance, and cited appliance data as separate inputs.

ASHRAE Chapter 17 typical residential cooling indoor condition is 24°C DB and 50–65% RH. Use 24°C/50% RH as the default unless the project brief or adopted criteria specify otherwise. For cooling outdoor design conditions, use location-specific design percentile data (ASHRAE climatic design conditions or NOAA Engineering Weather Data) and mean coincident wet bulb. A historical maximum ERA5 day is a stress-test case, not the default design condition.

### Ventilation and infiltration
For low-rise residential dwellings, use the locally adopted residential ventilation code. If ASHRAE 62.2-2022 is the accepted basis, its Equation 4-1b gives Qtot = 0.15 Afloor + 3.5 (Nbr + 1) L/s (Afloor in m²). Apply the applicable local-exhaust, infiltration-credit and ventilation-system provisions; do not automatically treat whole-dwelling ventilation as the room-by-room people ventilation rate. SBC 602 Table 5.2 includes an airtightness criterion (ACH50) but ACH50 is a pressurization-test result and must not be converted directly to natural infiltration ACH without a recognized infiltration model and inputs.

### Missing equipment / unusual loads
For ordinary homes, use the ASHRAE Chapter 17 aggregate residential internal-gain fallback when detailed schedules are absent. Do not add arbitrary refrigerator/cooking/TV wattages on top of that aggregate. For unusual or high-load equipment (commercial cooking, laundry plant, server racks, pumps, medical equipment, workshops), use nameplate/manufacturer data or a cited ASHRAE category default; include only the heat rejected into the conditioned zone and avoid double counting.

### Required report treatment
The report shall show a "Code/Standard Design Assumptions" table with each default, value, unit, source/edition/table or equation, applicability and tag. The executive summary shall say "FINAL CALCULATION ON DOCUMENTED CODE/STANDARD DESIGN BASIS" when all critical inputs have been extracted or filled with applicable sourced defaults. Do not print an orange preliminary warning merely because these documented assumptions were used. Include a normal-text qualification that assumed values must be checked against approved submittals before as-built verification. Only genuinely unresolved fundamentals (location, usable areas, building use, or unresolvable geometry) can block a final result.

### Executable standard-default resolver

Run `python scripts/standards_resolver.py input.json -o resolved_input.json --manifest defaults_manifest.json` before the RTS engine when (and only when) the input explicitly contains `design.standard_defaults`. The resolver is deliberately fail-closed:
- Requires `building_type: residential_low_rise`, `climate_zone: 1`, `conditioned_envelope: true`, and a documented `glazing_to_gross_wall_percent` to select SBC 602 Table 5.2 Zone 1.
- Requires explicit construction-role mappings `construction_roles.roof` and `construction_roles.mass_wall` to existing construction IDs. It adds only the equivalent R-value needed to reach the applicable code Umax, preserving drawn layers. It never invents an insulation product or physical thickness.
- Fills missing vertical-window U and SHGC values using the applicable Table 5.2 window-to-wall-ratio band. Existing extracted/manufacturer values are preserved; any code exceedance must be caught by audit.
- If room types are explicitly tagged as bedroom/sleeping and living/living_room/family, estimates residential design occupants as bedrooms + 1 and allocates one per bedroom plus one to living/family. It does not infer room type from room names.
- Optional ventilation resolution requires `ventilation_basis: ASHRAE_62.2_2022_4_1b` and integer `bedroom_count`; it calculates Qtot = 0.15 Afloor + 3.5 (Nbr + 1) L/s and allocates the total by conditioned room area. Confirm the edition is accepted by the AHJ and apply applicable local exhaust/infiltration provisions.
- Writes every resolved value to `register` with Code-Based/Standard-Based tags and source citation; writes a JSON manifest of applied and unresolved defaults.

Example:
```json
"design": {
  "standard_defaults": {
    "building_type": "residential_low_rise",
    "climate_zone": 1,
    "conditioned_envelope": true,
    "glazing_to_gross_wall_percent": 20,
    "construction_roles": {"roof": "roof_construction_id", "mass_wall": "external_wall_construction_id"},
    "ventilation_basis": "ASHRAE_62.2_2022_4_1b",
    "bedroom_count": 2
  }
}
```

This first resolver release does NOT automatically resolve residential aggregate people/lighting/appliance gains, infiltration, non-residential spaces, climate zones other than Zone 1, or non-low-rise scope. Those require additional verified source tables and dedicated engine modelling. Do not promote the report to Final while any such load-critical basis remains unresolved. Do not assume ASHRAE 62.2-2022 is adopted in every jurisdiction.

# Primary engine: scripts/rts_engine.py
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
