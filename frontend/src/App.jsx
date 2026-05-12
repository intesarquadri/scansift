// src/App.jsx — SaaS URL Router
// Routes:
//   /                    → Landing page (or merchant dashboard if logged in)
//   /login               → Merchant login
//   /dashboard           → Merchant dashboard (protected)
//   /scan/:slug          → Customer scanner (public, store-scoped)
//   /admin               → Super-admin portal (separate auth)

import { useState, useEffect } from "react";
import { AuthProvider, useAuth } from "./hooks/useAuth";
import { authApi } from "./api/client";
import LandingPage      from "./components/public/LandingPage";
import LoginScreen      from "./components/merchant/LoginScreen";
import MerchantApp      from "./components/merchant/MerchantApp";
import CustomerScanner  from "./components/customer/CustomerScanner";
import SuperAdminApp    from "./components/superadmin/SuperAdminApp";

// ── Simple client-side router ──────────────────────────────────────────────────
function getRoute() {
  const path = window.location.pathname;
  if (path.startsWith("/scan/")) return { name: "scanner", slug: path.replace("/scan/","").split("/")[0] };
  if (path.startsWith("/admin")) return { name: "admin" };
  if (path === "/login")         return { name: "login" };
  if (path === "/dashboard")     return { name: "dashboard" };
  return { name: "home" };
}

function navigate(path) {
  window.history.pushState({}, "", path);
  window.dispatchEvent(new Event("popstate"));
}

// ── Admin portal (separate auth state) ────────────────────────────────────────
function AdminPortal() {
  const [adminToken, setAdminToken] = useState(() => localStorage.getItem("ps_admin_token"));
  const [admin,      setAdmin]      = useState(() => { try { return JSON.parse(localStorage.getItem("ps_admin_user")); } catch { return null; } });
  const [email,      setEmail]      = useState("admin@scansift.io");
  const [password,   setPassword]   = useState("");
  const [loading,    setLoading]    = useState(false);
  const [error,      setError]      = useState(null);

  const login = async () => {
    setLoading(true); setError(null);
    try {
      const d = await authApi.adminLogin(email, password);
      localStorage.setItem("ps_admin_token", d.token);
      localStorage.setItem("ps_admin_user",  JSON.stringify(d.admin));
      setAdminToken(d.token); setAdmin(d.admin);
    } catch (e) { setError(e.message); }
    finally { setLoading(false); }
  };

  const logout = () => {
    localStorage.removeItem("ps_admin_token"); localStorage.removeItem("ps_admin_user");
    setAdminToken(null); setAdmin(null);
    navigate("/");
  };

  if (adminToken && admin) return <SuperAdminApp token={adminToken} admin={admin} onLogout={logout} />;

  return (
    <div className="min-h-screen bg-slate-900 flex items-center justify-center p-6" style={{ fontFamily:"'DM Sans',sans-serif" }}>
      <div className="w-full max-w-sm">
        <div className="text-center mb-8">
          <div className="text-4xl mb-3">🔐</div>
          <h1 className="text-2xl font-black text-white font-serif">Admin Access</h1>
          <p className="text-slate-400 text-sm mt-1">Scansift Platform Administration</p>
        </div>
        <div className="bg-slate-800 rounded-2xl p-6 border border-slate-700 space-y-4">
          <input type="email" value={email} onChange={e => setEmail(e.target.value)} placeholder="admin@scansift.io"
            className="w-full bg-slate-900 border border-slate-700 rounded-xl px-4 py-3 text-white text-sm focus:outline-none focus:ring-2 focus:ring-red-500 placeholder-slate-600" />
          <input type="password" value={password} onChange={e => setPassword(e.target.value)} placeholder="••••••••"
            onKeyDown={e => e.key === "Enter" && login()}
            className="w-full bg-slate-900 border border-slate-700 rounded-xl px-4 py-3 text-white text-sm focus:outline-none focus:ring-2 focus:ring-red-500 placeholder-slate-600" />
          {error && <p className="text-red-400 text-xs bg-red-900/30 rounded-lg px-3 py-2">{error}</p>}
          <button onClick={login} disabled={loading}
            className="w-full py-3 rounded-xl bg-red-600 hover:bg-red-500 disabled:opacity-60 text-white font-bold text-sm flex items-center justify-center gap-2 transition-colors">
            {loading ? "Signing in…" : "Admin Sign In"}
          </button>
        </div>
      </div>
    </div>
  );
}

// ── Merchant portal (AuthProvider scope) ─────────────────────────────────────
function MerchantPortal() {
  const { isAuthenticated } = useAuth();
  const [view, setView] = useState("login"); // login | signup | dashboard

  useEffect(() => {
    if (isAuthenticated) setView("dashboard");
  }, [isAuthenticated]);

  useEffect(() => {
    const path = window.location.pathname;
    if (path === "/login") setView("login");
    if (path === "/dashboard" && !isAuthenticated) setView("login");
    if (path === "/" && isAuthenticated) { setView("dashboard"); navigate("/dashboard"); }
  }, []);

  if (view === "dashboard" && isAuthenticated) return <MerchantApp />;
  if (view === "signup") return (
    <LandingPage
      onSignup={() => { setView("dashboard"); navigate("/dashboard"); }}
      onLogin={() => setView("login")}
    />
  );
  return (
    <LoginScreen
      onSignup={() => setView("signup")}
    />
  );
}

// ── Home route ────────────────────────────────────────────────────────────────
function HomeRoute() {
  const { isAuthenticated } = useAuth();
  useEffect(() => {
    if (isAuthenticated) navigate("/dashboard");
  }, [isAuthenticated]);

  return (
    <LandingPage
      onSignup={() => navigate("/login")}
      onLogin={() => navigate("/login")}
    />
  );
}

// ── Root ──────────────────────────────────────────────────────────────────────
export default function App() {
  const [route, setRoute] = useState(getRoute);

  useEffect(() => {
    const handler = () => setRoute(getRoute());
    window.addEventListener("popstate", handler);
    return () => window.removeEventListener("popstate", handler);
  }, []);

  // 404 for unknown routes
  const KNOWN = ["/", "/login", "/dashboard"];
  const isKnown = KNOWN.includes(window.location.pathname) ||
                  window.location.pathname.startsWith("/scan/") ||
                  window.location.pathname.startsWith("/admin");

  if (!isKnown) return (
    <div style={{minHeight:"100vh",display:"flex",alignItems:"center",justifyContent:"center",background:"#F8FAFC",fontFamily:"'DM Sans',sans-serif"}}>
      <div style={{textAlign:"center",padding:"2rem"}}>
        <div style={{fontSize:"4rem",marginBottom:"1rem"}}>🏷️</div>
        <h1 style={{fontSize:"1.75rem",fontWeight:900,color:"#1E293B",marginBottom:"0.5rem"}}>Page Not Found</h1>
        <p style={{color:"#64748B",marginBottom:"1.5rem"}}>That page doesn't exist.</p>
        <a href="/" style={{background:"#10B981",color:"white",padding:"0.75rem 1.5rem",borderRadius:"0.75rem",fontWeight:700,textDecoration:"none"}}>Back to Scansift</a>
      </div>
    </div>
  );

  return (
    <>
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=DM+Serif+Display&family=DM+Sans:wght@400;500;600;700;800;900&display=swap');
        *, *::before, *::after { box-sizing: border-box; }
        body { margin:0; font-family:'DM Sans',system-ui,sans-serif; }
        .font-serif { font-family:'DM Serif Display',Georgia,serif !important; }
        input[type=number]::-webkit-outer-spin-button,
        input[type=number]::-webkit-inner-spin-button { -webkit-appearance:none; }
        @keyframes fade-in   { from{opacity:0;transform:translateY(10px)} to{opacity:1;transform:translateY(0)} }
        @keyframes slide-down{ from{opacity:0;transform:translate(-50%,-16px)} to{opacity:1;transform:translate(-50%,0)} }
        .animate-fade-in    { animation:fade-in 0.3s ease both; }
        .animate-slide-down { animation:slide-down 0.35s cubic-bezier(0.34,1.56,0.64,1) both; }
      `}</style>

      {/* Customer scanner — completely public, no auth */}
      {route.name === "scanner" && <CustomerScanner slug={route.slug} />}

      {/* Admin portal — separate auth */}
      {route.name === "admin" && <AdminPortal />}

      {/* All merchant routes share AuthProvider */}
      {(route.name === "home" || route.name === "login" || route.name === "dashboard") && (
        <AuthProvider>
          {route.name === "home"      && <HomeRoute />}
          {route.name === "login"     && <MerchantPortal />}
          {route.name === "dashboard" && <MerchantPortal />}
        </AuthProvider>
      )}
    </>
  );
}
