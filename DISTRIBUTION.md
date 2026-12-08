# SUNAH Cooling Load AI — Distribution

This is the **skill source repository**, separate from the Android application repository.

## Build the two archives

Run from the repository root (`plugin.json`, `requirements.txt` and `packaging/build_packages.py` are already here):

```bash
python packaging/build_packages.py
```

It creates:

- `dist/SUNAH-Cooling-Load-AI-Skill.zip`: `SKILL.md` and supporting resources at archive root for direct skill upload.
- `dist/SUNAH-Cooling-Load-AI-Plugin.zip`: portable plugin with `plugin.json` at archive root and the skill under `skills/sunah-cooling-load-ai/`.

Do not upload the Android application archive or the whole GitHub source ZIP instead of these packages.

## Install the standalone skill

Where skill upload is enabled in ChatGPT, use **Plugins → Skills → Add → Upload from your computer**, select the standalone skill ZIP, review the scan, then install. Availability and upload controls depend on plan, workspace settings, and product surface. A public GitHub repository does not automatically install a skill for other users.

## Submit the public plugin

1. Build `SUNAH-Cooling-Load-AI-Plugin.zip`.
2. Open the OpenAI plugin publishing experience using an eligible verified developer identity.
3. Choose **Upload new or existing plugin** and upload the plugin ZIP.
4. Review automated metadata and skill findings; fix issues in source, increment `version` in `plugin.json`, rebuild, and upload again.
5. Complete the skills-only review flow and submit.
6. After approval, publish the approved version from the plugin dashboard.

This is intentionally a **skills-only** package: it does not declare an MCP server or claim to host a cloud calculation service. The skill provides workflow instructions; actual execution of Python scripts depends on the host providing a Python/code-execution environment and required dependencies.

## Engineering limitations

- The included extractor is for DXF; this package does not imply DWG support.
- Main RTS and audit scripts use Python standard-library modules.
- PDF generation requires ReportLab. Install with `pip install -r requirements.txt`.
- Heat-map generation may require Matplotlib.
- Do not claim an extraction, web lookup, script execution, or PDF export succeeded unless the host actually performed it.
- The BESTEST/ASHRAE 140 comparison is informal and limited; it is not certification or full annual validation.
- Outputs are engineering decision-support only and require licensed-engineer review before design, procurement, or construction use.

## Versioning

Keep `plugin.json` version aligned with each release. Publish the generated ZIP archives as GitHub Release assets and preserve the limitations above in release notes.
