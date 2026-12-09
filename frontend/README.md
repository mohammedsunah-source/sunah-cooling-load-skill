# SUNAH web frontend

React + Vite single-page application using Auth0 Universal Login.

## Local setup

1. Copy `.env.example` to `.env.local`.
2. Set `VITE_AUTH0_DOMAIN`, `VITE_AUTH0_CLIENT_ID`, `VITE_AUTH0_AUDIENCE`, and `VITE_APP_ORIGIN`.
3. Install and run:

```bash
npm install
npm run dev
```

## Auth0 application configuration

Create an Auth0 **Single Page Application** using the Regular Web Application? **No — choose Single Page Application**.

In the Auth0 SPA settings, add the exact frontend origin to:
- Allowed Callback URLs
- Allowed Logout URLs
- Allowed Web Origins

For local development use `http://localhost:5173`. Add the deployed HTTPS frontend origin as well.

Create an Auth0 API with identifier matching `VITE_AUTH0_AUDIENCE` (recommended: `https://sunah-cooling-load-api`) and signing algorithm **RS256**. The API audience must match `AUTH0_AUDIENCE` on the MCP server.

## Render static site

Create a separate **Static Site** from this repository:
- Root Directory: `frontend`
- Build Command: `npm install && npm run build`
- Publish Directory: `dist`

Set the three `VITE_*` variables in Render before deploying. Vite embeds these values at build time. These are public SPA settings; never add an Auth0 client secret to frontend variables.

## Security notes

- Universal Login is hosted by Auth0; this app never handles passwords.
- Tokens are held in memory by the Auth0 SDK and are requested silently only when needed.
- The API access-token audience is explicitly requested.
- The MCP endpoint is not exposed through an unauthenticated browser proxy. Use an MCP client that supports Streamable HTTP and Bearer tokens; the token's audience must match the server configuration.
- This frontend is an authenticated entry/workspace shell. It does not yet implement browser-side DXF uploads or MCP tool invocation.
