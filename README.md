# SUNAH Integrated Engineering AI

A portable engineering skill for **ChatGPT and Claude**, combining the original HVAC cooling-load workflow with the SUNAH Project Estimator AI module.

## Capabilities

### HVAC cooling-load engineering
- DXF room geometry, areas, openings and drawing text extraction.
- Governing-code and AHJ identification, climate/envelope/ventilation research.
- Room, zone, floor and building cooling-load calculations using the documented ASHRAE Radiant Time Series workflow.
- Audits, traceable assumptions, heat maps and English PDF reports.

### MEP project estimating and delivery
- BOQ validation, scope/unit checks and duplicate detection.
- DXF/IFC drawing inventory, takeoff and drawing-to-BOQ reconciliation.
- Quotation normalization, commercial comparison, cost build-up and procurement support.
- Vendor prequalification, material submittals and construction project planning (CPM foundation).

## Repository layout

- `SKILL.md` — umbrella skill and task routing.
- `scripts/`, `references/`, `assets/`, `examples/`, `validation/` — cooling-load engine and supporting resources.
- `project-estimator/` — integrated SUNAH Project Estimator AI v1.10.8 source, including its own `SKILL.md`, deterministic scripts, tests, references, templates and CPM foundation.
- `INTEGRATION.md` — integration scope, source revisions and known exclusions.

The two engineering workflows remain separated in code and evidence. Root `scripts/` is the cooling-load engine; `project-estimator/scripts/` is the BOQ/takeoff/estimating engine.

## Install

Build the combined skill archive:
```bash
python packaging/build_packages.py
```
The ZIP keeps the umbrella `SKILL.md` at its root and includes `project-estimator/` as a supporting module. Upload it through the Skills interface supported by your ChatGPT or Claude account.

## Runtime requirements and limitations

Install Python dependencies with `pip install -r requirements.txt`. The host must provide file access and Python execution to run the scripts and generate reports/workbooks. If the host cannot execute a script or inspect an output, it must disclose that limitation and must not claim the operation succeeded.

PDF remains a supporting document format only; it is not an accepted drawing input for geometry extraction, measurement, takeoff or drawing-to-BOQ reconciliation. DWG, RVT and DGN require a documented supported conversion. See `project-estimator/docs/DRAWING_FORMAT_SUPPORT.md`.

The ASHRAE 140 comparison for the cooling-load engine is informal and limited, not certification or full annual validation. The CPM module is a relative-offset foundation, not a complete contractual schedule. All outputs require qualified engineering review before design, procurement or construction.

## License

See `LICENSE` and `project-estimator/LICENSE` for the included source licenses.
