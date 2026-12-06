---
name: sunah-cooling-load-ai
description: Engineering cooling-load skill (SUNAH). Extracts data from CAD drawings (DXF first; DWG/PDF when tools allow), identifies the governing code/AHJ worldwide (SBC, ASHRAE, CIBSE, EN/ISO, IMC/IECC), looks up thermal properties, climate and ventilation data from codes and open sources, lists ALL genuinely missing inputs in ONE single message, calculates room/zone/floor/building cooling loads, and issues a final professional PDF report (always in English). Use whenever the user mentions cooling load, heat gain, حمل التبريد، أحمال التبريد، حساب الأحمال الحرارية، DXF/CAD plans for HVAC, U-value/SHGC lookup, TR/kW/BTU-h sizing, or an HVAC load calculation report - even if they do not say "skill" or "report".
---

# SUNAH Cooling Load AI

Turns drawings + project data into a documented, defensible cooling-load study and a final PDF report.
Governing rule: **extract first, check code second, calculate third, document every value, then issue the report.**
Never state a result you cannot defend. Never invent a value.

## 0. Relevance discipline (read first)

- Answer only what the cooling-load task needs. No general HVAC lectures, no unrelated suggestions, no filler, no narrating internal steps.
- If the user asks something outside the study, answer in one line only if it directly affects the study; otherwise say it is outside this study's scope and continue the task.
- Chat replies and the missing-inputs message follow the user's language (Arabic or English). The final PDF report is **always in English**, regardless of the user's language. Keep technical terms and units untranslated (U-value, SHGC, kW, BTU/h, TR, CFM).
- Do not ask for anything already present in the files, the chat, the drawings, the applicable code, ASHRAE data or other open sources. Do not repeat a question the user already answered.

## 1. Workflow

1. **Receive** - list the uploaded files; read each one. If a file is referenced but missing, say so once, inside the missing-inputs message (step 5).
2. **Extract** - for DXF run `python scripts/dxf_extract.py <file.dxf> -o extracted.json` (uses `ezdxf` if installed, otherwise a built-in parser). Read `references/cad-extraction.md` for the checks to apply. Mark every area/window as *measured* (geometry) or *text-stated*; unclosed or ambiguous items are **Unverified**, never repaired by guessing.
3. **Identify the reference** - country, city, AHJ, governing code and edition, scope of applicability (building type, height, use). Do not assume Saudi because the user writes Arabic. Record binding code vs. calculation-method standard separately.
4. **Research** (use web_search / web_fetch; do not skip) - search in this order before declaring anything unavailable:
   1. The governing code (e.g. SBC 601/602 energy provisions, IECC, local energy code) for envelope U-values/SHGC limits, ventilation and thermal requirements.
   2. ASHRAE: 62.1/62.2 ventilation, 90.1 envelope, 55 comfort, Fundamentals (occupancy gains, lighting/equipment densities, glazing data), climatic design data (ASHRAE Climatic Design Conditions / Weather Data Viewer).
   3. Other open sources: national met services, EnergyPlus/EPW weather files, CIBSE Guide A, EN/ISO tables, manufacturer-independent databases.
   Record source name, edition, section/table, page where possible. See `references/value-classification.md`.
5. **Single missing-inputs message** (see section 2). Send it **once**, only after steps 2-4 are exhausted.
6. **Calculate** - see `references/calculation-method.md`. Claim RTS or Heat Balance only if the full steps were really executed; otherwise name the method actually used.
7. **Review** - units, double counting, sensible/latent balance, non-coincident peaks, reasonableness check (W/m² only as a sanity check, never as the result).
8. **Issue the PDF** - section 4.

If critical inputs are still missing after the user's reply, issue a **partial** report that clearly shows what is complete, what is not, and withholds the final load/TR (see section 3).

## 2. The single missing-inputs message

Goal: one message, one pass, zero redundancy.

Include an item **only if** it is (a) essential to the calculation and (b) not obtainable from the drawings, the applicable code, ASHRAE, or the open sources searched in step 4. Everything else is filled from a reference or a declared design assumption and shown in the report, not asked.

Format (short; Arabic or English per user):

1. One line: what was extracted and what was found from code/ASHRAE/open sources (counts only, no long lists).
2. **Missing inputs** - numbered, each item in one line with:
   - what is needed,
   - where it was looked for (drawing / code name / ASHRAE / source) and why it was not found,
   - effect on the result if left unanswered,
   - the proposed default the user can simply approve (when a defensible one exists).
3. One closing line: reply with the numbers + values, or "approve defaults" for the items that have one.

Rules: no optional questions, no preference questions, no more than one message of this type per study, no second round for secondary items (use a declared assumption and list it under Assumptions). A secondary gap never stops the work.

Typical items that are legitimately missing (check each before asking): project location if absent everywhere; building type/use if not inferable; floor-to-ceiling height; actual wall/roof/glazing build-up when the user wants as-built rather than code-reference values; wall orientation reference (true north) when the drawing has no north arrow; adjacent unconditioned/underground conditions; special process loads.

## 3. Hard rules (non-negotiable)

- Never invent thermal, climatic or geometric values. Never attribute a value to a code that does not state it.
- Code limits are not the installed product's properties; label code-reference build-ups as a *design scenario*, not as-built.
- Never use a W/m² rule of thumb as a final load. Never derive CFM from total load with a fixed factor; use sensible load, supply/room ΔT and air properties.
- Do not sum room peaks as the building peak; report coincident peak only if calculated.
- Do not claim shading was analysed unless it was; record exclusions as assumptions.
- Do not show a final load/TR if core inputs (location/climate, areas, envelope properties, occupancy basis) are unresolved.
- Every value gets one tag: **Extracted, Code-Based, Standard-Based, Weather-Based, Assumed, User-Provided, Unverified**, with source, unit and use.

## 4. Final PDF report

Build with `python scripts/build_report.py report.json -o SUNAH_Cooling_Load_Report.pdf` (English; do not pass `--lang ar` unless the user explicitly asks for an Arabic report later).
Prepare `report.json` per the schema in `references/report-structure.md` (21 sections: cover, project data, executive summary, scope, codes, weather, design conditions, drawing analysis, envelope, glazing, internal loads, ventilation, method, room results, apartment/floor/building results, sensible/latent/total tables, assumptions, limitations, references, calculation appendix). Include only calculated results, no filler, units consistent (kW, BTU/h, TR), page numbers, tag column on every input table.

All report text in `report.json` (summary, sections, assumptions, limitations) is written in English; Arabic room names from the drawing are given as an English translation plus the original name in the appendix only.

After building, open the PDF pages as images and check tables, alignment and Arabic rendering before presenting with `present_files`. Final chat message: 2-3 lines (what the PDF covers, total result or what is withheld and why). No extra explanation.

## 5. Reference files

- `references/cad-extraction.md` - DXF checks, room/window recognition, verification
- `references/value-classification.md` - tags, source citation, research order
- `references/calculation-method.md` - load components, RTS/HB honesty rules, ventilation, units
- `references/report-structure.md` - report.json schema and section list
