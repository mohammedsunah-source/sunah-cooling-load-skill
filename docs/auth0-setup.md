# Auth0 integration for SUNAH MCP

## What this change protects

The MCP HTTP endpoint validates Auth0 access tokens before forwarding requests to the SUNAH tools. It expects an **API access token** issued for the SUNAH API audience; an ID token from the browser login flow is not accepted.

## Auth0 configuration

1. In the Auth0 Dashboard, create an API for SUNAH.
2. Set its Identifier to a stable URI, for example `https://sunah-cooling-load-api`.
3. Use RS256 signing.
4. Create a separate application for the SUNAH user interface (SPA or regular web application, depending on the frontend architecture).
5. Configure the UI's allowed callback, logout, and web-origin URLs using the actual deployed frontend URLs.
6. Request an access token for the SUNAH API Identifier from the UI.

## Render environment variables

Set these on the `sunah-cooling-load-mcp` service:

- `AUTH0_DOMAIN`: the Auth0 tenant domain, e.g. `your-tenant.region.auth0.com` (HTTPS URL is also accepted).
- `AUTH0_AUDIENCE`: exactly the API Identifier configured in Auth0.

When both values are set, the MCP endpoint validates RS256 signatures against the tenant JWKS and checks issuer, audience, expiration, issued-at time, and subject. If only one Auth0 value is set, startup fails closed.

`SUNAH_API_TOKEN` remains as a temporary legacy fallback only when neither Auth0 setting is configured. Remove it after Auth0 access-token validation has been verified in production.

## Frontend status

The current repository contains the SUNAH skill and MCP backend; it does not contain a web/mobile frontend or its package manifest. Therefore, this backend change does not yet add visible login/signup screens. The frontend repository and framework are needed to integrate the matching Auth0 SDK and configure exact callback/logout URLs.

## Security notes

- Never put an Auth0 client secret in browser code.
- Do not send an ID token to the MCP API; send an access token with the SUNAH API audience.
- Do not treat possession of a valid login session as authorization for every future feature. Add API scopes/permissions and enforce them per tool before exposing privileged or paid functionality.
- A qualified developer should review the deployment configuration and test login, token expiry, invalid audience, invalid issuer, and logout/session behavior before production use.
