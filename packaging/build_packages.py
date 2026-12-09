#!/usr/bin/env python3
"""Build standalone SUNAH Skill and portable ChatGPT Plugin ZIP archives.

Run from the repository root:
    python packaging/build_packages.py

Outputs:
    dist/SUNAH-Cooling-Load-AI-Skill.zip
    dist/SUNAH-Cooling-Load-AI-Plugin.zip
"""
from __future__ import annotations

import json
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
SKILL_NAME = "sunah-cooling-load-ai"
INCLUDE_DIRS = ("scripts", "references", "assets", "examples", "validation")
INCLUDE_FILES = ("SKILL.md", "LICENSE", "requirements.txt")


def validate() -> dict:
    manifest_path = ROOT / "plugin.json"
    skill_path = ROOT / "SKILL.md"
    if not manifest_path.is_file() or not skill_path.is_file():
        raise SystemExit("ERROR: plugin.json and SKILL.md must exist at repository root.")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    mcp_path = ROOT / "mcp.json"
    if not mcp_path.is_file():
        raise SystemExit("ERROR: mcp.json is required for the remote MCP plugin package.")
    mcp_config = json.loads(mcp_path.read_text(encoding="utf-8"))
    if not isinstance(mcp_config.get("mcpServers"), dict) or not mcp_config["mcpServers"]:
        raise SystemExit("ERROR: mcp.json must declare at least one MCP server.")
    for server_name, server in mcp_config["mcpServers"].items():
        if server.get("type") != "streamable-http" or not str(server.get("url", "")).startswith("https://"):
            raise SystemExit(f"ERROR: MCP server {server_name!r} must use streamable-http and a public HTTPS URL.")
        auth = server.get("extensions", {}).get("com.openai", {}).get("auth", {})
        if auth.get("type") != "oauth" or auth.get("client", {}).get("mode") != "dcr":
            raise SystemExit(f"ERROR: MCP server {server_name!r} must declare OAuth DCR authentication.")
    if manifest.get("name") != SKILL_NAME or not manifest.get("version"):
        raise SystemExit("ERROR: invalid plugin name or missing version.")

    for rel in INCLUDE_DIRS:
        if not (ROOT / rel).is_dir():
            raise SystemExit(f"ERROR: required directory is missing: {rel}")
    for rel in INCLUDE_FILES:
        if not (ROOT / rel).is_file():
            raise SystemExit(f"ERROR: required file is missing: {rel}")
    for rel in ("mcp_server/server.py", "mcp_server/auth.py", "mcp_server/requirements.txt"):
        if not (ROOT / rel).is_file():
            raise SystemExit(f"ERROR: required MCP server file is missing: {rel}")

    text = skill_path.read_text(encoding="utf-8")
    if not text.startswith("---\n") or "\nname:" not in text or "\ndescription:" not in text:
        raise SystemExit("ERROR: SKILL.md must contain name and description YAML frontmatter.")
    if not (ROOT / "assets" / "icon.png").is_file():
        raise SystemExit("ERROR: assets/icon.png is required by the plugin manifest.")
    return manifest


def copy_skill(destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    for rel in INCLUDE_FILES:
        shutil.copy2(ROOT / rel, destination / rel)
    for rel in INCLUDE_DIRS:
        shutil.copytree(
            ROOT / rel,
            destination / rel,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"),
        )


def zip_directory(source: Path, archive: Path) -> None:
    archive.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in sorted(p for p in source.rglob("*") if p.is_file()):
            zf.write(path, path.relative_to(source).as_posix())


def main() -> int:
    manifest = validate()
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)

    # Direct skill upload: SKILL.md and resources are at ZIP root.
    skill_stage = DIST / "_skill"
    copy_skill(skill_stage)
    skill_zip = DIST / "SUNAH-Cooling-Load-AI-Skill.zip"
    zip_directory(skill_stage, skill_zip)

    # Plugin upload: manifest at ZIP root, skill in its standard folder,
    # plus the deployed MCP server source for the integrated distribution.
    plugin_stage = DIST / "_plugin"
    plugin_stage.mkdir()
    shutil.copy2(ROOT / "plugin.json", plugin_stage / "plugin.json")
    shutil.copy2(ROOT / "mcp.json", plugin_stage / "mcp.json")
    (plugin_stage / "assets").mkdir()
    shutil.copy2(ROOT / "assets" / "icon.png", plugin_stage / "assets" / "icon.png")
    copy_skill(plugin_stage / "skills" / SKILL_NAME)
    shutil.copytree(
        ROOT / "mcp_server",
        plugin_stage / "mcp_server",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"),
    )
    shutil.copy2(ROOT / "render.yaml", plugin_stage / "render.yaml")
    plugin_zip = DIST / "SUNAH-Cooling-Load-AI-Plugin.zip"
    zip_directory(plugin_stage, plugin_zip)

    shutil.rmtree(skill_stage)
    shutil.rmtree(plugin_stage)
    print(f"Plugin: {manifest['name']} v{manifest['version']}")
    print(f"Created: {skill_zip}")
    print(f"Created: {plugin_zip}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
