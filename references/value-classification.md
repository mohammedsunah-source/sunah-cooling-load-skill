# Value classification and research order

Tags: Extracted | Code-Based | Standard-Based | Weather-Based | Assumed | User-Provided | Unverified.
Each recorded value: name, value, unit, tag, source (document, edition, section/table, page), how used.

Research order before anything is "not available": (1) governing code for the stated building type, (2) ASHRAE (62.1/62.2, 90.1, 55, Fundamentals, climatic design data), (3) national met service / EPW weather files / CIBSE / EN / ISO. Check scope of applicability of every table (residential-only tables must not be used for other occupancies). Do not copy a value from a different code without stating why.

Climate: nearest suitable station, station name and source, design frequency (e.g. 0.4% / 1%), DB/MCWB/WB, RH, altitude/pressure, solar data. Never mix mean temperatures with design temperatures.

Indoor conditions: user setpoint if given, else a reference design point for the occupancy, recorded as Assumed and adjustable.


## Default design-basis sources (checked 2026-12-11)

- Saudi Building Code Center, SBC 602 (2024), Saudi Code for Energy Conservation — Residential Buildings, official scope and applicability (low-rise residential buildings of three floors or less): https://sbc.gov.sa/ar/BC/Pages/buildingcode/BCDetails.aspx?codeId=602&year=2024
- Saudi Building Code residential technical guide, SBC 602 Table 5.2, Zone 1, pp. 173–174 (envelope U/R and fenestration limits): https://sbc.gov.sa/ar/BC/Lists/SBCTechnicalEvidence/Attachments/179/الدليل%20الاسترشادي%20للكود%20السعودي%20للمباني%20السكنية%20SBC%201101-1102%20للمقاولين.pdf
- ASHRAE Handbook—Fundamentals 2025, Chapter 17, Residential Cooling and Heating Load Calculations: typical indoor cooling design conditions; 1% design DB and mean coincident WB guidance; Noc = bedrooms + 1 when unknown; aggregate residential internal sensible/latent equations and limitations: https://handbook.ashrae.org/Handbooks/F25/SI/F25_Ch17/F25_Ch17_si.aspx
- ASHRAE Handbook—Fundamentals 2025, Chapter 18, Nonresidential Cooling and Heating Load Calculations: source-resolved internal heat gain methods and the need to document peak rates, schedules and latent fractions: https://handbook.ashrae.org/Handbooks/F25/IP/F25_Ch18/F25_Ch18_ip.aspx
- ANSI/ASHRAE Standard 62.2-2022, Equation 4-1b (only when this edition is accepted by the AHJ/project): Qtot = 0.15 Afloor + 3.5 (Nbr + 1) L/s: https://studylib.net/doc/27638077/ashrae-62.2-2022
- ASHRAE official standards page for current 62.1/62.2 editions and applicability: https://www.ashrae.org/Technical-Resources/Bookstore/Standards-62-1-62-2

Citing rules: a code maximum U-value is a compliance ceiling, not an as-built property; a code LPD is an allowance, not installed lighting wattage; ACH50 is not natural ACH; ASHRAE Chapter 17 residential aggregate gains are representative U.S. home estimates, not an equipment inventory or universal schedule. Mark all such inputs Code-Based/Standard-Based and disclose their applicability and limitations.
