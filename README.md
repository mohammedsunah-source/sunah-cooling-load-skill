# SUNAH COOLING LOAD AI — Global Edition

A bilingual Arabic/English HVAC cooling-load engineering skill for Claude-compatible skill workflows.

## Capabilities
- Room-by-room and whole-building cooling-load workflows.
- User-selected local codes, editions, and ASHRAE calculation methods, including RTS.
- CAD drawing intake for **DWG and DXF**, when compatible CAD-reading or conversion tools are available.
- Extraction and audit of rooms, areas, heights, wall orientation, openings, layers, blocks, layouts, and XREFs where supported.
- Transparent treatment of glazing dimensions, code performance criteria, weather data, occupancy, sensible/latent gains, and assumptions.
- Professional calculation report template.

## DWG/DXF compatibility
DWG is a proprietary binary format. A skill cannot guarantee that every runtime can decode DWG directly. If the active environment lacks a DWG-capable reader, the skill must ask for a DXF export or plotted PDF and must not claim it parsed the DWG. Preserve units, layers, blocks, layouts, and XREF dependencies during conversion.

## Engineering limitations
This is an engineering assistant, not a certified load-calculation engine or code-compliance authority. It must not invent code values, weather data, window dimensions, occupancy densities, or material properties. It must not claim compliance without verifying the selected authority's current official documents. A simple UA check is not a complete dynamic RTS/Heat Balance calculation.

## Repository contents
```text
sunah-cooling-load-skill/
├── SKILL.md
├── README.md
└── references/
    ├── global-code-selection.md
    └── report-template.md
```

## Install
1. Download the repository as ZIP.
2. Keep the folder structure intact.
3. In Claude, open Settings / Customize → Skills (menu labels may vary).
4. Upload the ZIP as a skill and enable it.

The skill responds in Arabic or English based on the user's language.
