# Report structure and report.json schema

Sections (in order): 1 Cover (SUNAH) | 2 Project/client/location | 3 Report no., revision, date | 4 Executive summary | 5 Project description & scope | 6 Codes & standards | 7 Weather data & sources | 8 Design conditions | 9 Drawing & area analysis | 10 Envelope thermal properties | 11 Windows & glazing | 12 Occupancy & internal loads | 13 Ventilation & infiltration | 14 Method & equations | 15 Room results | 16 Apartment/floor/building results | 17 Sensible/latent/total tables | 18 Assumptions | 19 Limitations & unverified data | 20 References | 21 Appendix: calculations & verification.

report.json:
{
 "meta": {"title","project","client","location","report_no","revision","date","prepared_by","status":"final|preliminary|partial","preliminary_reason":"(preliminary only)","withheld_reason":"(partial only)"},
 "summary": ["bullet", ...],
 "sections": [ {"title": "...", "paragraphs": ["..."], "table": {"columns": [...], "rows": [[...]]} } ],
 "values": [ {"name","value","unit","tag","source","use"} ],
 "results": {"rooms": [ {"name","area_m2","sensible_kw","latent_kw","total_kw"} ],
             "building": {"sensible_kw","latent_kw","total_kw"} or null when withheld},
 "assumptions": ["..."], "limitations": ["..."], "references": ["..."]
}
Building BTU/h and TR are derived by the script from total_kw. Status "preliminary": the PDF shows an orange PRELIMINARY notice with preliminary_reason; add the sensitivity table as a section and list open-model inputs under assumptions. Status "partial": building may be null; the PDF then shows a "withheld" notice with the reason.

Logo: drawn by build_report.py on the cover (inverse, large) and in the header of every page. No extra fields needed.
