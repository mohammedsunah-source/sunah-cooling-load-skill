# SUNAH Cooling Load AI — Skills-only distribution

This repository contains one portable skill for ChatGPT and Claude. It intentionally does not include a plugin manifest, MCP server, OAuth configuration, cloud deployment or hosted API.

## Build
From the repository root:
```bash
python packaging/build_packages.py
```
The command creates exactly one archive: `dist/SUNAH-Cooling-Load-AI-Skill.zip`.
The ZIP contains `SKILL.md` at its root and the supporting `scripts/`, `references/`, `assets/`, `examples/`, `validation/`, `LICENSE`, and `requirements.txt`.

## Install
Upload the standalone ZIP using the Skills interface available in your ChatGPT or Claude account. Availability and execution features depend on the host product, account and workspace settings.

## Runtime requirements
The skill is a set of portable instructions and supporting resources. The host must provide file access and Python execution to run the included scripts and create PDFs. Install dependencies with `pip install -r requirements.txt`.
If Python execution or a required dependency is unavailable, the assistant must disclose that limitation and must not claim a script ran or a PDF was generated.

## Engineering limitations
- DXF extraction is supported; DWG support is not implied.
- The BESTEST/ASHRAE 140 comparison is informal and limited, not certification or full annual validation.
- Outputs are engineering decision-support and require qualified engineer review.
