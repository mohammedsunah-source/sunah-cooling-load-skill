from __future__ import annotations

import json
import os
from typing import Any
from urllib.parse import urlparse

import jwt


class Auth0JWTMiddleware:
    """OAuth 2.1 resource-server gate for Auth0-issued RS256 access tokens.

    Auth0 remains the authorization server. This middleware validates access
    tokens; it does not perform login, issue tokens, or store client secrets.
    """

    def __init__(
        self,
        app: Any,
        *,
        issuer: str | None,
        audience: str | None,
        public_url: str | None,
        required_scope: str = "sunah:calculate",
    ) -> None:
        self.app = app
        self.issuer = (issuer or "").strip()
        self.audience = (audience or "").strip()
        self.public_url = (public_url or "").strip().rstrip("/")
        self.required_scope = required_scope.strip() or "sunah:calculate"
        self._jwks_client: jwt.PyJWKClient | None = None

    @property
    def configured(self) -> bool:
        return bool(self.issuer and self.audience and self.public_url)

    @property
    def resource_url(self) -> str:
        return f"{self.public_url}/mcp"

    @property
    def metadata_url(self) -> str:
        return f"{self.public_url}/.well-known/oauth-protected-resource/mcp"

    def _metadata(self) -> dict[str, Any]:
        return {
            "resource": self.resource_url,
            "authorization_servers": [self.issuer],
            "scopes_supported": [self.required_scope],
            "bearer_methods_supported": ["header"],
        }

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        if path in {
            "/.well-known/oauth-protected-resource",
            "/.well-known/oauth-protected-resource/mcp",
        }:
            if not self.configured:
                await self._respond(send, 503, {"error": "OAuth is not configured on SUNAH."})
            else:
                await self._respond(send, 200, self._metadata())
            return

        if not self.configured:
            await self._respond(
                send,
                503,
                {"error": "OAuth configuration is incomplete. Set AUTH0_ISSUER, AUTH0_AUDIENCE and SUNAH_PUBLIC_URL."},
            )
            return

        headers = dict(scope.get("headers", []))
        supplied = headers.get(b"authorization", b"").decode("latin-1")
        scheme, _, token = supplied.partition(" ")
        if scheme.lower() != "bearer" or not token.strip():
            await self._unauthorized(send, "Authentication required")
            return

        try:
            if self._jwks_client is None:
                parsed = urlparse(self.issuer)
                if parsed.scheme != "https" or not parsed.netloc:
                    raise ValueError("AUTH0_ISSUER must be an HTTPS issuer URL.")
                jwks_uri = f"{self.issuer.rstrip('/')}/.well-known/jwks.json"
                self._jwks_client = jwt.PyJWKClient(jwks_uri, cache_jwk_set=True)
            signing_key = self._jwks_client.get_signing_key_from_jwt(token)
            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256"],
                audience=self.audience,
                issuer=self.issuer,
                options={"require": ["exp", "iat", "iss", "aud"]},
            )
        except Exception:
            await self._unauthorized(send, "Invalid or expired access token")
            return

        scopes = set(str(claims.get("scope", "")).split())
        permissions = claims.get("permissions", [])
        if isinstance(permissions, list):
            scopes.update(str(item) for item in permissions)
        if self.required_scope not in scopes:
            await self._respond(
                send,
                403,
                {"error": "insufficient_scope", "required_scope": self.required_scope},
                extra_headers=[
                    (
                        b"www-authenticate",
                        f'Bearer error="insufficient_scope", scope="{self.required_scope}"'.encode("ascii"),
                    )
                ],
            )
            return

        await self.app(scope, receive, send)

    async def _unauthorized(self, send: Any, description: str) -> None:
        challenge = (
            'Bearer error="invalid_token", '
            f'error_description="{description}", '
            f'resource_metadata="{self.metadata_url}"'
        )
        await self._respond(
            send,
            401,
            {"error": "unauthorized", "message": description},
            extra_headers=[(b"www-authenticate", challenge.encode("utf-8"))],
        )

    @staticmethod
    async def _respond(
        send: Any,
        status: int,
        payload: dict[str, Any],
        extra_headers: list[tuple[bytes, bytes]] | None = None,
    ) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = [
            (b"content-type", b"application/json; charset=utf-8"),
            (b"content-length", str(len(body)).encode("ascii")),
            *(extra_headers or []),
        ]
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
