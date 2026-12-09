from __future__ import annotations

import asyncio
import os
import time
from typing import Any
from urllib.parse import urlparse

import jwt
from jwt import InvalidTokenError, PyJWKClient
from mcp.server.auth.provider import AccessToken, TokenVerifier


class Auth0JWTVerifier(TokenVerifier):
    """Verify Auth0 RS256 access tokens for the exact SUNAH MCP resource."""

    def __init__(self, *, issuer: str, audience: str, jwks_uri: str) -> None:
        parsed = urlparse(issuer)
        if parsed.scheme != "https" or not parsed.netloc:
            raise ValueError("AUTH0_ISSUER must be an HTTPS issuer URL.")
        if not audience.startswith("https://"):
            raise ValueError("SUNAH_MCP_RESOURCE_URL must be an HTTPS URL.")
        self.issuer = issuer
        self.audience = audience
        self.jwks = PyJWKClient(jwks_uri, cache_jwk_set=True, lifespan=300)

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            signing_key = await asyncio.to_thread(
                self.jwks.get_signing_key_from_jwt, token
            )
            claims: dict[str, Any] = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256"],
                audience=self.audience,
                issuer=self.issuer,
                leeway=30,
                options={"require": ["exp", "iss", "aud", "sub"]},
            )
        except InvalidTokenError:
            return None

        # Auth0 may put permissions in either "scope" or "permissions",
        # depending on the API's RBAC/token settings.
        raw_scope = claims.get("scope", "")
        scopes = raw_scope.split() if isinstance(raw_scope, str) else []
        permissions = claims.get("permissions", [])
        if isinstance(permissions, list):
            scopes.extend(p for p in permissions if isinstance(p, str))
        scopes = sorted(set(scopes))

        subject = claims.get("sub")
        client_id = claims.get("azp") or claims.get("client_id") or subject
        if not isinstance(subject, str) or not isinstance(client_id, str):
            return None

        expires_at = claims.get("exp")
        if not isinstance(expires_at, (int, float)) or expires_at <= time.time():
            return None

        return AccessToken(
            token=token,
            client_id=client_id,
            scopes=scopes,
            expires_at=int(expires_at),
            resource=self.audience,
            subject=subject,
            claims=claims,
        )


def load_auth0_settings() -> tuple[Auth0JWTVerifier, str, str]:
    """Load Auth0 configuration; fail closed when required values are absent."""
    domain = os.getenv("AUTH0_DOMAIN", "").strip().removeprefix("https://").removesuffix("/")
    issuer = os.getenv("AUTH0_ISSUER", "").strip() or (f"https://{domain}/" if domain else "")
    resource_url = os.getenv(
        "SUNAH_MCP_RESOURCE_URL",
        "https://sunah-cooling-load-mcp.onrender.com/mcp",
    ).strip().rstrip("/")
    if not domain and issuer:
        domain = urlparse(issuer).netloc
    if not domain or not issuer or not resource_url:
        raise RuntimeError(
            "Auth0 is not configured. Set AUTH0_DOMAIN (or AUTH0_ISSUER) "
            "and SUNAH_MCP_RESOURCE_URL in the service environment."
        )
    if not resource_url.startswith("https://"):
        raise RuntimeError("SUNAH_MCP_RESOURCE_URL must use HTTPS.")
    jwks_uri = f"https://{domain}/.well-known/jwks.json"
    verifier = Auth0JWTVerifier(
        issuer=issuer,
        audience=resource_url,
        jwks_uri=jwks_uri,
    )
    return verifier, issuer, resource_url
