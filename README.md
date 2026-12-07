<p align="center">
  <img src="assets/icon.png" alt="SUNAH Cooling Load AI logo" width="160">
</p>

<h1 align="center">SUNAH Cooling Load AI</h1>

<p align="center">A Claude skill for HVAC cooling-load calculation: DXF plan in, branded PDF report out.</p>

## What it does

- Extracts rooms, areas and openings from a DXF plan.
- Identifies the governing building code for the project location (for example SBC in Saudi Arabia, ASHRAE, CIBSE, EN/ISO, IMC/IECC) and looks up envelope data (U-values, SHGC) and ventilation requirements from the code and open sources.
- Calculates cooling load per room, zone, floor and building with an ASHRAE RTS (Radiant Time Series) engine.
- Lists every missing input in a single message instead of asking one at a time.
- Issues an English PDF report with a plan heat map. Every value is tagged with its source, and no value is invented.

## Contents

- `SKILL.md` - skill instructions
- `references/` - reference data and method notes
- `scripts/` - DXF extraction, RTS engine, psychrometrics, report builder
- `assets/` - logo files
- `examples/` - test fixture
- `validation/` - BESTEST (ASHRAE 140) Case 600/900 check and its limits

## Validation status

The RTS engine was compared with BESTEST Case 600/900 on design-day conditions only. This is not a pass/fail certification and not a TMY3 annual comparison. See `validation/README.md` for the numbers and limits. Do not describe this tool as validated.

## Important

This is a decision-support tool. A licensed engineer must review the inputs and results before they are used for design or procurement. Verify code values against the official edition.

## License

MIT. See `LICENSE`. Provided as is, without warranty.

## Contact

Eng. Mohammed Sunah - mohammed.sunah@gmail.com
