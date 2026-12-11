# Calculation method

Components per room: walls, roof, glazing conduction, glazing solar, people (sensible+latent), lighting, equipment/plug loads (sensible and latent where justified), ventilation (sensible+latent), infiltration if applicable. Totals per room, apartment/zone, floor, building in kW, BTU/h, TR (1 TR = 3.517 kW = 12,000 BTU/h).

## Mandatory internal gains — ASHRAE basis

Internal gains are mandatory inputs, not optional add-ons. Research the applicable edition of ASHRAE Handbook—Fundamentals, Chapter 18 (nonresidential cooling loads: people, lighting, motors/appliances/equipment) and Chapter 19 where schedules/time variation are relevant. Record the exact edition, chapter, table/section, page or URL, category/activity and units. Do not invent table references.

- **People:** establish room design population/occupant density from project data and space use; determine activity and use the relevant ASHRAE sensible and latent heat rates separately in W/person. Keep the heat-gain population distinct from the ASHRAE 62.1 ventilation population unless they are demonstrably the same basis.
- **Lighting:** derive installed watts from luminaire schedules and fixture wattages. If unavailable, use a justified category-specific lighting power density from the applicable adopted energy code/ASHRAE 90.1 or other checked ASHRAE data, clearly distinguishing code allowance from installed load. Account for justified use/special-allowance and ballast/driver losses; treat lighting as predominantly sensible unless evidence says otherwise.
- **Equipment/plug loads/motors/appliances:** inventory each source from schedules, electrical drawings, specifications or nameplates. Determine actual input power, quantity, operating/load factor, diversity/coincidence, fraction of power released into the conditioned zone, heat rejection location and schedule. Nameplate watts are not automatically equal to room heat gain. Separate sensible and latent fractions only where justified by moisture/process data.
- Prevent double counting with lighting, people, ventilation, fan/pump heat, process loads and loads already included in another component. A verified absence may be zero; missing information must never be silently converted to zero.
- Document each input in `register` with value, unit, tag, source and use; document sources in `references`. If no defensible source/input exists, list the gap in the one missing-inputs message or label the explicit assumption and its effect.

Current input schema supports global `gains.person_sensible_w`, `gains.person_latent_w`, optional `gains.lighting_w_m2`, and per-room `people`, `lighting_w_m2`, `equipment_w_m2`. Current RTS engine treats these gains as constant over the 24-hour design day; it does not yet model hourly schedules, per-equipment inventories, equipment latent fractions, or source-specific diversity. Do not claim those features were simulated. Until implemented and regression-tested, use a justified design-period profile, disclose the limitation, and do not apply arbitrary diversity factors.

Method honesty: RTS or Heat Balance may be named only if the full procedure (radiant/convective split, time series/weighting factors, hourly solar and temperature profiles) was executed. Otherwise state the method actually used and its limitation.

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
