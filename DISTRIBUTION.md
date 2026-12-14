# SUNAH Integrated Engineering AI — Skills-only distribution

This repository builds one portable skill archive for ChatGPT and Claude. The root `SKILL.md` is the entry point; the complete MEP estimating module is bundled under `project-estimator/`. The package does not require a plugin manifest, MCP server, OAuth configuration, cloud deployment or hosted API.

## Build

From the repository root:
```bash
python packaging/build_packages.py
```
The command creates `dist/SUNAH-Cooling-Load-AI-Skill.zip`. The archive contains the root `SKILL.md`, cooling-load scripts/references/assets/examples/validation, and the full text/source tree under `project-estimator/`.

## Install

Upload the ZIP using the Skills interface available in your ChatGPT or Claude account. Availability and execution features depend on the host product, account and workspace settings.

## Runtime requirements

Install dependencies with `pip install -r requirements.txt`. The host must provide file access and Python execution. If Python execution or a required dependency is unavailable, disclose that limitation and do not claim a script ran or a PDF/workbook was generated.

## Engineering limitations

- DXF extraction is supported; DWG support is not implied.
- PDF is not accepted as a drawing input for geometry extraction, measurement, takeoff or drawing-to-BOQ reconciliation.
- The cooling-load engine's ASHRAE 140 comparison is informal and limited, not certification or full annual validation.
- CPM currently calculates relative schedule offsets; calendar, resource, progress and delay-analysis capabilities are not complete.
- Outputs are engineering decision-support and require qualified engineer review.
