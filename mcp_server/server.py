from __future__ import annotations

import base64
import binascii
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP
import uvicorn

from auth import OAuthBearerMiddleware

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

mcp = FastMCP(
    "SUNAH Cooling Load AI",
    instructions=(
        "SUNAH provides HVAC cooling-load engineering tools. Inspect DXF data, "
        "identify missing inputs, and never invent units, weather, constructions, "
        "U-values, SHGC, occupancy, or ventilation rates. Clearly distinguish "
        "the ASHRAE RTS engine from the preliminary steady-state engine. "
        "Engineering outputs require qualified engineer review."
    ),
    host="0.0.0.0",
    port=int(os.getenv("PORT", "10000")),
    stateless_http=True,
    json_response=True,
)

MAX_DXF_BYTES = 10 * 1024 * 1024


def _safe(value: Any) -> Any:
    return json.loads(json.dumps(value, ensure_ascii=False, default=str))


@mcp.tool()
def sunah_get_engine_info() -> dict[str, Any]:
    """Describe available SUNAH engines, workflow, and engineering limitations."""
    return {
        "name": "SUNAH Cooling Load AI",
        "engines": {
            "dxf": "ASCII DXF geometry and text extraction",
            "rts": "SUNAH ASHRAE Radiant Time Series engine",
            "preliminary": "Steady-state hourly design-day calculation; not RTS/Heat Balance",
            "psychrometrics": "SUNAH psychrometric calculations used by the engines",
        },
        "workflow": [
            "Analyze the DXF and inspect warnings.",
            "Confirm units and room geometry with the user.",
            "Collect missing, verified design and construction inputs.",
            "Run the selected calculation engine.",
            "Review assumptions and limitations before engineering use.",
        ],
        "limitations": [
            "DXF extraction does not guarantee room-boundary recognition for every CAD convention.",
            "Unknown drawing units are not silently converted.",
            "The preliminary engine is not ASHRAE RTS or Heat Balance.",
            "The RTS engine contains documented simplifications; consult references/calculation-method.md.",
            "A qualified engineer must verify inputs, code editions, assumptions, and results.",
        ],
    }


@mcp.tool()
def sunah_analyze_dxf(dxf_base64: str) -> dict[str, Any]:
    """Analyze an ASCII DXF file supplied as base64. Maximum decoded size is 10 MB."""
    if not isinstance(dxf_base64, str) or not dxf_base64.strip():
        return {"ok": False, "error": "dxf_base64 is required."}
    try:
        raw = base64.b64decode(dxf_base64, validate=True)
    except (binascii.Error, ValueError):
        return {"ok": False, "error": "Invalid base64 input."}
    if len(raw) > MAX_DXF_BYTES:
        return {"ok": False, "error": "DXF exceeds the 10 MB limit."}
    try:
        import dxf_extract
        with tempfile.NamedTemporaryFile(suffix=".dxf") as tmp:
            tmp.write(raw)
            tmp.flush()
            result = dxf_extract.build(tmp.name)
        return {"ok": True, "analysis": _safe(result)}
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


@mcp.tool()
def sunah_calculate_rts(input_data: dict[str, Any]) -> dict[str, Any]:
    """Run the existing SUNAH RTS engine. Supply a complete input matching input_rts.json."""
    if not isinstance(input_data, dict):
        return {"ok": False, "error": "input_data must be a JSON object."}
    required = ["location", "design", "indoor", "gains", "ventilation", "constructions", "rooms"]
    missing = [k for k in required if k not in input_data]
    if missing:
        return {"ok": False, "error": "Missing required top-level fields.", "missing": missing}
    try:
        import rts_engine
        return {"ok": True, "method": "SUNAH ASHRAE RTS", "result": _safe(rts_engine.compute(input_data))}
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


@mcp.tool()
def sunah_calculate_preliminary(input_data: dict[str, Any]) -> dict[str, Any]:
    """Run the preliminary steady-state engine. This is not ASHRAE RTS or Heat Balance."""
    if not isinstance(input_data, dict):
        return {"ok": False, "error": "input_data must be a JSON object."}
    required = ["location", "design", "indoor", "gains", "ventilation", "rooms"]
    missing = [k for k in required if k not in input_data]
    if missing:
        return {"ok": False, "error": "Missing required top-level fields.", "missing": missing}
    try:
        import cooling_calc
        return {
            "ok": True,
            "method": "Steady-state hourly design day",
            "status": "preliminary",
            "warning": "This is not ASHRAE RTS or Heat Balance.",
            "result": _safe(cooling_calc.compute(input_data)),
        }
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


@mcp.tool()
def sunah_run_selftest() -> dict[str, Any]:
    """Run repository internal-consistency tests; these are not ASHRAE 140 certification."""
    script = SCRIPTS / "selftest.py"
    if not script.exists():
        return {"ok": False, "error": "scripts/selftest.py was not found."}
    try:
        p = subprocess.run(
            [sys.executable, str(script)],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=90,
            check=False,
        )
        return {
            "ok": p.returncode == 0,
            "returncode": p.returncode,
            "stdout": p.stdout[-10000:],
            "stderr": p.stderr[-4000:],
            "notice": "Internal consistency checks only; not ASHRAE 140 certification.",
        }
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "Self-test timed out after 90 seconds."}


if __name__ == "__main__":
    app = mcp.streamable_http_app()
    app = OAuthBearerMiddleware(
        app,
        issuer=os.getenv("AUTH0_ISSUER"),
        audience=os.getenv("AUTH0_AUDIENCE"),
        public_url=os.getenv("SUNAH_PUBLIC_URL"),
        required_scope=os.getenv("SUNAH_REQUIRED_SCOPE", "sunah:calculate"),
        legacy_token=os.getenv("SUNAH_API_TOKEN"),
        openai_challenge=os.getenv("OPENAI_APPS_CHALLENGE"),
    )
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "10000")))
