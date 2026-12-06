# SUNAH COOLING LOAD AI — Global Edition

A bilingual (Arabic/English) Claude Skill for HVAC cooling-load engineering.

## What it does
- Guides room-by-room and building cooling-load calculations.
- Lets the user select the governing country, jurisdiction, building code, edition, and calculation standards.
- Supports workflows involving ASHRAE, CIBSE, EN/ISO, IMC, IECC, and other local or project-specific standards, subject to source verification.
- Documents inputs, assumptions, envelope properties, sensible/latent loads, exclusions, and unresolved items.
- Includes a professional calculation report template and a small Python helper for unit conversions and steady-state UA checks.

## Important engineering limitations
This skill is an engineering assistant, not a certified load-calculation engine or code-compliance authority. It must not invent code values or claim compliance without checking the selected authority's current official documents. The included Python helper does not perform a complete dynamic ASHRAE cooling-load calculation.

## Repository contents
```text
sunah-cooling-load-ai-skill/
├── SKILL.md
├── README.md
├── references/
│   ├── global-code-selection.md
│   └── report-template.md
└── scripts/
    └── engineering_checks.py
```

## Install in Claude
1. Download this repository as a ZIP, or download the skill package.
2. Keep the skill folder structure intact.
3. In Claude, open **Settings / Customize → Skills** (the exact menu may vary by interface).
4. Choose the option to create or upload a skill and upload the ZIP package.
5. Enable the skill. If prompted, enable code execution/file creation for script-related tasks.

## Example prompts
- `Calculate the cooling load for a 5 m × 4 m bedroom in Jeddah. Use the Saudi code edition I specify.`
- `Estimate the cooling load for a 120 m² office in London. Ask me which UK standards and editions govern the project.`
- `Use the 2021 IMC and 2021 IECC for this project. Identify missing inputs before calculating.`

## Language
The skill responds in Arabic or English based on the user's language.

## Maintainer
SUNAH COOLING LOAD AI
