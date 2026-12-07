# BESTEST (ASHRAE 140) Case 600/900 check - NOT a pass/fail certification
Engine: rts_engine design-day RTS, Hottel clear sky, Denver 39.76N, 27 C setpoint, 200 W (60% radiant), 0.5 ACH infiltration added hourly outside the engine, window SHGC 0.789 constant.
Reference peak sensible cooling (kW, BESTEST min/max): Case 600 5.965-7.188; Case 900 2.888-3.932.
Results (kW): Case 600 - 5.1 (15 Jul, 33.9 C), 6.2 (16 Aug), 6.8-7.2 (12 Sep, 30-33.9 C); Case 900 - 3.8, 4.6, 5.0-5.4.
Temperatures other than the 0.4% DB are scenario values, not TMY data. The reference peak comes from the annual TMY3 file (725650TY.CSV), which was not available here.
Conclusion: the low-mass case lands in/near the reference band; the high-mass case is within the band only on the July day and overshoots on autumn days (storage and angle-dependent SHGC are simplified). Open: run with the real TMY3 hourly solar via design.solar_series.

## Update: angular SHGC (design.shgc_angular = true, generic curve 1-(theta/90)^5, Assumed)
Case 600: 3.96 (15 Jul), 5.29 (16 Aug), 6.76 (12 Sep) kW. Case 900: 2.89, 3.87, 4.94 kW.
Reference: 600 = 5.97-7.19; 900 = 2.89-3.93. The curve reduces the overshoot of the high-mass case; real TMY3 data are still needed for a proper comparison. Default stays OFF.
