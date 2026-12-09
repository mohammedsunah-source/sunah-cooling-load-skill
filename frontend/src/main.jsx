import React from "react";
import ReactDOM from "react-dom/client";
import { Auth0Provider } from "@auth0/auth0-react";
import App from "./App.jsx";
import "./style.css";

const domain = import.meta.env.VITE_AUTH0_DOMAIN;
const clientId = import.meta.env.VITE_AUTH0_CLIENT_ID;
const audience = import.meta.env.VITE_AUTH0_AUDIENCE;
const redirectUri = import.meta.env.VITE_APP_ORIGIN || window.location.origin;

function ConfigurationError() {
  return <main className="setup-screen"><div className="brand-mark">S</div><p className="eyebrow">SUNAH COOLING LOAD AI</p><h1>Finish Auth0 configuration</h1><p className="muted">Set VITE_AUTH0_DOMAIN, VITE_AUTH0_CLIENT_ID and VITE_AUTH0_AUDIENCE in your frontend environment, then rebuild the site.</p><p className="hint">No secrets are required in the browser. Do not add an Auth0 client secret here.</p></main>;
}

if (!domain || !clientId || !audience) {
  ReactDOM.createRoot(document.getElementById("root")).render(<ConfigurationError />);
} else {
  ReactDOM.createRoot(document.getElementById("root")).render(
    <React.StrictMode>
      <Auth0Provider domain={domain} clientId={clientId} authorizationParams={{ redirect_uri: redirectUri, audience, scope: "openid profile email" }} cacheLocation="memory" useRefreshTokens={false}>
        <App />
      </Auth0Provider>
    </React.StrictMode>
  );
}
