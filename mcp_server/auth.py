from __future__ import annotations

import hmac
import json
from typing import Any


class BearerTokenMiddleware:
    """Require one shared Bearer token for every HTTP request to the MCP app.

    The service fails closed (503) when SUNAH_API_TOKEN is not configured.
    """

    def __init__(self, app: Any, token: str | None) -> None:
        self.app = app
        self.token = token.encode("utf-8") if token else b""

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        if not self.token:
            await self._respond(
                send,
                503,
                {"error": "MCP authentication is not configured. Set SUNAH_API_TOKEN."},
            )
            return

        headers = dict(scope.get("headers", []))
        supplied = headers.get(b"authorization", b"")
        expected = b"Bearer " + self.token

        if not hmac.compare_digest(supplied, expected):
            await self._respond(
                send,
                401,
                {"error": "Unauthorized. A valid Bearer token is required."},
                extra_headers=[(b"www-authenticate", b'Bearer realm="SUNAH MCP"')],
            )
            return

        await self.app(scope, receive, send)

    @staticmethod
    async def _respond(
        send: Any,
        status: int,
        payload: dict[str, str],
        extra_headers: list[tuple[bytes, bytes]] | None = None,
    ) -> None:
        body = json.dumps(payload).encode("utf-8")
        headers = [
            (b"content-type", b"application/json; charset=utf-8"),
            (b"content-length", str(len(body)).encode("ascii")),
            *(extra_headers or []),
        ]
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
