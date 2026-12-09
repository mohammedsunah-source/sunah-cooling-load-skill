<p align="center">
  <img src="assets/icon.png" alt="SUNAH Cooling Load AI logo" width="160">
</p>

<h1 align="center">SUNAH Cooling Load AI</h1>

<p align="center">A Claude skill for HVAC cooling-load calculation: DXF plan in, branded PDF report out.</p>

## What it does

- Extracts rooms, areas and openings from a DXF plan.
- Identifies the governing building code for the project location (for example SBC in Saudi Arabia, ASHRAE, CIBSE, EN/ISO, IMC/IECC) and looks up envelope data (U-values, SHGC) and ventilation requirements from the code and open sources.
- Calculates cooling load per room, zone, floor and building with an ASHRAE RTS (Radiant Time Series) engine.
- Lists every missing input in a single message instead of asking one at a time.
- Issues an English PDF report with a plan heat map. Every value is tagged with its source, and no value is invented.

## Contents

- `SKILL.md` - skill instructions
- `references/` - reference data and method notes
- `scripts/` - DXF extraction, RTS engine, psychrometrics, report builder
- `assets/` - logo files
- `examples/` - test fixture
- `validation/` - BESTEST (ASHRAE 140) Case 600/900 check and its limits

## Validation status

The RTS engine was compared with BESTEST Case 600/900 on design-day conditions only. This is not a pass/fail certification and not a TMY3 annual comparison. See `validation/README.md` for the numbers and limits. Do not describe this tool as validated.

## Important

This is a decision-support tool. A licensed engineer must review the inputs and results before they are used for design or procurement. Verify code values against the official edition.

## License

MIT. See `LICENSE`. Provided as is, without warranty.

## Contact

Eng. Mohammed Sunah - mohammed.sunah@gmail.com


## Auth0 OAuth protection for the MCP server

The HTTP MCP endpoint is an OAuth-protected resource. Auth0 issues access tokens; SUNAH validates them and does not issue tokens or store Auth0 client secrets.

Configure the Render web service with:
- `AUTH0_ISSUER=https://YOUR_TENANT.us.auth0.com/`
- `AUTH0_AUDIENCE=https://YOUR_PUBLIC_RENDER_HOST/mcp`
- `SUNAH_PUBLIC_URL=https://YOUR_PUBLIC_RENDER_HOST`
- `SUNAH_REQUIRED_SCOPE=sunah:calculate`

In Auth0, create an API using the exact audience above, select **RS256**, and add an API permission named `sunah:calculate`. Grant that permission to the OAuth client that will obtain access tokens. Request an access token for the API audience and include the permission in the token's `scope` claim.

SUNAH validates the RS256 signature against the Auth0 JWKS, plus issuer, audience, expiry, and the configured scope. It publishes OAuth Protected Resource Metadata at:
- `/.well-known/oauth-protected-resource`
- `/.well-known/oauth-protected-resource/mcp`

The Auth0 tenant is the authorization server. This service is not an OAuth authorization server and does not implement dynamic client registration; the MCP host must support a pre-registered Auth0 client / authorization-server configuration. Never put an Auth0 client secret in this resource server. The legacy `SUNAH_API_TOKEN` is used only when Auth0 issuer/audience are not configured.
