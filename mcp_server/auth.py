from __future__ import annotations

import hmac
import json
import os
from typing import Any
from urllib.parse import urlparse

import jwt
from jwt import PyJWKClient


class BearerTokenMiddleware:
    """Protect the MCP HTTP endpoint with Auth0 access tokens.

    Configure AUTH0_DOMAIN and AUTH0_AUDIENCE to enable RS256 JWT validation.
    SUNAH_API_TOKEN remains available only as a legacy fallback when Auth0 is
    not configured. If either Auth0 setting is supplied without the other, the
    service fails closed rather than silently falling back.
    """

    def __init__(self, app: Any, token: str | None = None) -> None:
        self.app = app
        self.legacy_token = (token or os.getenv("SUNAH_API_TOKEN", "")).encode("utf-8")

        raw_domain = os.getenv("AUTH0_DOMAIN", "").strip()
        self.audience = os.getenv("AUTH0_AUDIENCE", "").strip()
        self.auth0_configured = bool(raw_domain or self.audience)
        self.issuer = ""
        self.jwks_client = None

        if raw_domain:
            domain_url = raw_domain if "://" in raw_domain else f"https://{raw_domain}"
            parsed = urlparse(domain_url)
            if parsed.scheme != "https" or not parsed.netloc:
                raise ValueError("AUTH0_DOMAIN must be an Auth0 domain or HTTPS URL.")
            self.issuer = domain_url.rstrip("/") + "/"

        if self.auth0_configured and not (self.issuer and self.audience):
            raise ValueError("Set both AUTH0_DOMAIN and AUTH0_AUDIENCE to enable Auth0.")

        if self.auth0_configured:
            jwks_url = f"{self.issuer}.well-known/jwks.json"
            self.jwks_client = PyJWKClient(jwks_url, cache_jwk_set=True)

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        supplied = headers.get(b"authorization", b"")
        if not supplied.startswith(b"Bearer "):
            await self._respond(send, 401, {"error": "A Bearer access token is required."},
                                extra_headers=[(b"www-authenticate", b'Bearer realm="SUNAH MCP"')])
            return

        token = supplied[7:].decode("utf-8", errors="ignore").strip()
        if not token:
            await self._respond(send, 401, {"error": "Bearer access token is empty."})
            return

        if self.auth0_configured:
            try:
                assert self.jwks_client is not None
                signing_key = self.jwks_client.get_signing_key_from_jwt(token).key
                claims = jwt.decode(
                    token,
                    signing_key,
                    algorithms=["RS256"],
                    audience=self.audience,
                    issuer=self.issuer,
                    options={"require": ["exp", "iat", "sub"]},
                )
                scope.setdefault("state", {})["auth"] = {
                    "sub": claims["sub"],
                    "scope": claims.get("scope", ""),
                    "permissions": claims.get("permissions", []),
                }
            except (jwt.PyJWTError, ValueError, KeyError) as exc:
                await self._respond(
                    send,
                    401,
                    {"error": "Invalid or expired Auth0 access token.", "detail": str(exc)},
                    extra_headers=[(b"www-authenticate", b'Bearer error="invalid_token"')],
                )
                return
        else:
            if not self.legacy_token:
                await self._respond(
                    send,
                    503,
                    {"error": "Authentication is not configured. Set AUTH0_DOMAIN and AUTH0_AUDIENCE."},
                )
                return
            if not hmac.compare_digest(supplied, b"Bearer " + self.legacy_token):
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
