from __future__ import annotations

import asyncio
import hmac
import json
import os
from typing import Any
from urllib.parse import urlparse

import jwt
from jwt import PyJWKClient


class OAuthBearerMiddleware:
    """Validate Auth0 RS256 access tokens and publish OAuth protected-resource metadata.

    Auth0 is the authorization server; SUNAH is only the protected resource.
    No client secret is required by this resource server.
    """

    def __init__(self, app: Any, issuer: str | None, audience: str | None,
                 public_url: str | None, required_scope: str | None = None,
                 legacy_token: str | None = None,
                 openai_challenge: str | None = None) -> None:
        self.app = app
        self.issuer = (issuer or "").rstrip("/") + "/" if issuer else ""
        self.audience = (audience or "").rstrip("/")
        self.public_url = (public_url or "").rstrip("/")
        self.required_scope = (required_scope or "").strip()
        self.legacy_token = (legacy_token or "").encode("utf-8")
        self.openai_challenge = (openai_challenge or "").strip()
        self.jwks = PyJWKClient(f"{self.issuer}.well-known/jwks.json") if self.issuer else None

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        if path == "/.well-known/openai-apps-challenge" and scope.get("method") == "GET":
            if self.openai_challenge:
                body = self.openai_challenge.encode("utf-8")
                await send({"type": "http.response.start", "status": 200, "headers": [
                    (b"content-type", b"text/plain; charset=utf-8"),
                    (b"content-length", str(len(body)).encode("ascii")),
                ]})
                await send({"type": "http.response.body", "body": body})
            else:
                await self._respond(send, 404, {"error": "OpenAI domain verification challenge is not configured."})
            return
        if path in {
            "/.well-known/oauth-protected-resource",
            "/.well-known/oauth-protected-resource/mcp",
        } and scope.get("method") == "GET":
            await self._respond(send, 200, self._metadata())
            return

        # OAuth configuration is mandatory when an issuer is configured.
        if self.issuer and self.audience and self.jwks:
            headers = dict(scope.get("headers", []))
            supplied = headers.get(b"authorization", b"").decode("latin-1")
            if not supplied.startswith("Bearer "):
                await self._unauthorized(send, "invalid_token")
                return
            token = supplied[7:].strip()
            try:
                signing_key = await asyncio.to_thread(self.jwks.get_signing_key_from_jwt, token)
                claims = jwt.decode(
                    token,
                    signing_key.key,
                    algorithms=["RS256"],
                    audience=self.audience,
                    issuer=self.issuer,
                    options={"require": ["exp", "iat", "iss", "aud"]},
                )
                if self.required_scope:
                    scopes = set(str(claims.get("scope", "")).split())
                    if self.required_scope not in scopes:
                        await self._respond(
                            send, 403,
                            {"error": "insufficient_scope", "required_scope": self.required_scope},
                            [(b"www-authenticate",
                              f'Bearer error="insufficient_scope", scope="{self.required_scope}"'.encode())],
                        )
                        return
            except Exception:
                await self._unauthorized(send, "invalid_token")
                return
            await self.app(scope, receive, send)
            return

        # Backward-compatible shared-token mode only when OAuth is not configured.
        if self.legacy_token:
            headers = dict(scope.get("headers", []))
            supplied = headers.get(b"authorization", b"")
            if hmac.compare_digest(supplied, b"Bearer " + self.legacy_token):
                await self.app(scope, receive, send)
                return
            await self._unauthorized(send, "invalid_token")
            return

        await self._respond(send, 503, {"error": "OAuth is not configured. Set AUTH0_ISSUER and AUTH0_AUDIENCE."})

    def _metadata(self) -> dict[str, Any]:
        issuer = self.issuer.rstrip("/")
        resource = self.audience or (self.public_url + "/mcp")
        result: dict[str, Any] = {
            "resource": resource,
            "authorization_servers": [issuer] if issuer else [],
            "bearer_methods_supported": ["header"],
        }
        if self.required_scope:
            result["scopes_supported"] = [self.required_scope]
        return result

    @staticmethod
    async def _respond(send: Any, status: int, payload: dict[str, Any],
                       extra_headers: list[tuple[bytes, bytes]] | None = None) -> None:
        body = json.dumps(payload).encode("utf-8")
        headers = [
            (b"content-type", b"application/json; charset=utf-8"),
            (b"content-length", str(len(body)).encode("ascii")),
            *(extra_headers or []),
        ]
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})

    async def _unauthorized(self, send: Any, error: str) -> None:
        metadata_url = self.public_url + "/.well-known/oauth-protected-resource/mcp"
        challenge = f'Bearer realm="SUNAH MCP", error="{error}", resource_metadata="{metadata_url}"'
        await self._respond(
            send, 401, {"error": error},
            [(b"www-authenticate", challenge.encode("utf-8"))],
        )


# Backward-compatible import name for deployments or tests referencing the old class.
BearerTokenMiddleware = OAuthBearerMiddleware
