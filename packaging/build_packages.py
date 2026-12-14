#!/usr/bin/env python3
"""Build the standalone SUNAH skill ZIP for ChatGPT and Claude."""
from __future__ import annotations
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / 'dist'
INCLUDE_DIRS = ('scripts', 'references', 'assets', 'examples', 'validation', 'project-estimator')
INCLUDE_FILES = ('SKILL.md', 'LICENSE', 'requirements.txt')

def validate() -> None:
    skill = ROOT / 'SKILL.md'
    if not skill.is_file():
        raise SystemExit('ERROR: SKILL.md is missing.')
    text = skill.read_text(encoding='utf-8')
    if not text.startswith('---\n') or '\nname:' not in text or '\ndescription:' not in text:
        raise SystemExit('ERROR: SKILL.md must contain name and description YAML frontmatter.')
    for rel in INCLUDE_FILES:
        if not (ROOT / rel).is_file():
            raise SystemExit(f'ERROR: required file is missing: {rel}')
    for rel in INCLUDE_DIRS:
        if not (ROOT / rel).is_dir():
            raise SystemExit(f'ERROR: required directory is missing: {rel}')
    for rel in ('scripts/rts_engine.py', 'scripts/dxf_extract.py', 'scripts/audit.py', 'scripts/build_report.py', 'project-estimator/SKILL.md', 'project-estimator/scripts/dxf_takeoff.py', 'project-estimator/scripts/reconcile.py', 'project-estimator/planning/cpm.py'):
        if not (ROOT / rel).is_file():
            raise SystemExit(f'ERROR: required skill component is missing: {rel}')

def main() -> int:
    validate()
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)
    stage = DIST / '_skill'
    stage.mkdir()
    for rel in INCLUDE_FILES:
        shutil.copy2(ROOT / rel, stage / rel)
    for rel in INCLUDE_DIRS:
        shutil.copytree(ROOT / rel, stage / rel, ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '.DS_Store'))
    archive = DIST / 'SUNAH-Cooling-Load-AI-Skill.zip'
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in sorted(p for p in stage.rglob('*') if p.is_file()):
            zf.write(path, path.relative_to(stage).as_posix())
    shutil.rmtree(stage)
    with zipfile.ZipFile(archive) as zf:
        print(f'Created: {archive} ({len(zf.namelist())} files)')
    return 0

if __name__ == '__main__':
    sys.exit(main())
