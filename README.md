# SUNAH Cooling Load AI

A portable, skills-only HVAC cooling-load assistant for **ChatGPT and Claude**. Upload the skill ZIP to a supported skill interface; no MCP server, OAuth setup, Render deployment, or plugin manifest is required.

## What the skill does
- Extracts room geometry, areas, openings and text from DXF drawings.
- Identifies the governing code and authority having jurisdiction for the project location.
- Researches code, climate, envelope, ventilation and internal-load inputs, recording sources and assumptions.
- Calculates room, zone, floor and building cooling loads using the documented ASHRAE Radiant Time Series workflow, including hourly occupancy, lighting and equipment profiles with sensible/latent source breakdowns.
- Audits inputs and results, flags missing or inconsistent data, and prepares an English PDF report when the host can execute the included scripts and dependencies.

## Skill contents
- `SKILL.md` — main instructions and workflow.
- `references/` — calculation method, CAD extraction, value classification and report structure.
- `scripts/` — DXF extraction, RTS engine, audits, psychrometrics, heat maps and PDF report generation.
- `assets/` — SUNAH branding.
- `examples/` — illustrative input fixtures.
- `validation/` — internal checks and benchmark comparison notes.

## Install
Download the standalone skill ZIP from the repository's GitHub Actions artifact or Releases, then upload it through the Skills interface supported by your ChatGPT or Claude account.
The ZIP has `SKILL.md` at its root with its supporting folders alongside it. There is no plugin ZIP and no MCP service in this repository.

## Runtime requirements and limitations
The skill instructions are portable across ChatGPT and Claude. Actual execution of the included Python scripts and PDF generation requires a host runtime that supports file access and Python execution. Install dependencies from `requirements.txt` where needed. If the host cannot execute scripts, it must say so and must not claim that DXF extraction, calculation scripts, or PDF export ran.
The DXF extractor does not imply DWG support. The BESTEST/ASHRAE 140 comparison is informal and limited; it is not certification or full annual validation. Outputs are engineering decision-support and require qualified engineer review before design, procurement or construction.

## Build the skill ZIP
```bash
python packaging/build_packages.py
```
Output: `dist/SUNAH-Cooling-Load-AI-Skill.zip`.

## License
MIT. See `LICENSE`.
