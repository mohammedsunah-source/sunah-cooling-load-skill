import { useAuth0 } from "@auth0/auth0-react";

function Mark() { return <div className="brand-mark">S</div>; }

export default function App() {
  const { isLoading, isAuthenticated, user, loginWithRedirect, logout, error, getAccessTokenSilently } = useAuth0();

  async function showTokenStatus() {
    try {
      const token = await getAccessTokenSilently();
      alert(token ? "Auth0 access token acquired successfully. It is kept in memory and was not displayed." : "No access token returned.");
    } catch (e) {
      alert("Could not obtain an API access token. Check the Auth0 API audience and SPA settings. " + (e?.message || ""));
    }
  }

  if (isLoading) return <main className="center"><div className="spinner" /><p>Loading secure workspace…</p></main>;

  return <div className="app-shell">
    <header className="topbar"><div className="brand"><Mark/><div><strong>SUNAH</strong><span>COOLING LOAD AI</span></div></div><span className="secure"><i/> AUTH0 SECURED</span></header>
    <main className="hero">
      <section className="hero-copy"><p className="eyebrow">ENGINEERING INTELLIGENCE</p><h1>Cooling load analysis.<br/><em>Built for engineers.</em></h1><p className="lead">A focused workspace for HVAC design calculations, DXF analysis and engineering review.</p>
        <div className="feature-list"><div><b>01</b><span><strong>DXF drawing analysis</strong><small>Extract geometry and identify missing inputs.</small></span></div><div><b>02</b><span><strong>ASHRAE RTS workflow</strong><small>Structured cooling-load calculations with traceable assumptions.</small></span></div><div><b>03</b><span><strong>Engineering review</strong><small>Clear limitations and qualified-engineer verification.</small></span></div></div>
      </section>
      <section className="auth-panel">
        <div className="panel-glow"/>
        {!isAuthenticated ? <><p className="eyebrow">SECURE ACCESS</p><h2>Welcome to SUNAH</h2><p className="muted">Sign in to access your engineering workspace.</p>{error && <p className="error">{error.message}</p>}<button className="primary" onClick={() => loginWithRedirect()}>Sign in / Create account <span>↗</span></button><p className="fine">Authentication is handled by Auth0. SUNAH does not store your password.</p></> :
        <><p className="eyebrow">AUTHENTICATED SESSION</p><h2>Welcome back.</h2><div className="profile">{user?.picture ? <img src={user.picture} alt="Profile"/> : <div className="avatar">{(user?.name || "S").slice(0,1).toUpperCase()}</div>}<div><strong>{user?.name || "SUNAH user"}</strong><small>{user?.email || "Signed in"}</small></div></div><div className="session-status"><i/> Your identity is verified by Auth0.</div><button className="primary" onClick={showTokenStatus}>Verify API access token <span>↗</span></button><button className="secondary" onClick={() => logout({ logoutParams: { returnTo: window.location.origin } })}>Sign out</button><p className="fine">Your access token is requested only when needed and is not shown or stored in local storage.</p></>}
      </section>
    </main>
    <footer><span>© {new Date().getFullYear()} SUNAH Cooling Load AI</span><span>Engineering decision-support · Not a substitute for professional review</span></footer>
  </div>;
}
