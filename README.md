# SUNAH Cooling Load AI

MCP server for SUNAH HVAC cooling-load tools. The remote Streamable HTTP endpoint is protected with Auth0-issued OAuth 2.1 access tokens.

## Authentication
See docs/AUTH0_OAUTH_SETUP_AR.md. The server validates RS256 JWTs against Auth0 JWKS and advertises Protected Resource Metadata. Configure AUTH0_DOMAIN and the canonical MCP resource URL in Render. No Auth0 client secret belongs on this resource server.

## Tools
- sunah_get_engine_info
- sunah_analyze_dxf
- sunah_calculate_rts
- sunah_calculate_preliminary
- sunah_run_selftest

Engineering outputs require qualified engineer review. The preliminary steady-state engine is not ASHRAE RTS or Heat Balance.
