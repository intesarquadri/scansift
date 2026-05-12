// src/components/merchant/LoginScreen.jsx
import { useState } from "react";
import { useAuth } from "../../hooks/useAuth";
import { Spinner } from "../shared";

export default function LoginScreen({ onSignup }) {
  const { login, loading, error, clearError } = useAuth();
  const [email,    setEmail]    = useState("");
  const [password, setPassword] = useState("");

  const handle = async () => {
    clearError();
    try { await login(email, password); } catch {}
  };

  return (
    <div className="min-h-screen bg-slate-900 flex items-center justify-center p-6" style={{ fontFamily: "'DM Sans', sans-serif" }}>
      <div className="w-full max-w-sm">
        {/* Logo */}
        <div className="text-center mb-10">
          <div className="w-16 h-16 mx-auto bg-emerald-500 rounded-2xl flex items-center justify-center mb-4 shadow-lg shadow-emerald-900/50 text-3xl">🏷️</div>
          <h1 className="text-3xl font-black text-white font-serif">Scansift</h1>
          <p className="text-slate-400 text-sm mt-1">Sign in to your store dashboard</p>
        </div>

        <div className="bg-slate-800 rounded-2xl p-6 border border-slate-700 space-y-5">
          <div className="space-y-4">
            <div>
              <label className="text-xs font-semibold text-slate-400 uppercase tracking-wider block mb-1.5">Email</label>
              <input type="email" value={email} onChange={e => setEmail(e.target.value)}
                onKeyDown={e => e.key === "Enter" && handle()}
                className="w-full bg-slate-900 border border-slate-700 rounded-xl px-4 py-3 text-white text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent transition-all placeholder-slate-600"
                placeholder="owner@yourstore.com" />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-400 uppercase tracking-wider block mb-1.5">Password</label>
              <input type="password" value={password} onChange={e => setPassword(e.target.value)}
                onKeyDown={e => e.key === "Enter" && handle()}
                className="w-full bg-slate-900 border border-slate-700 rounded-xl px-4 py-3 text-white text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent transition-all placeholder-slate-600"
                placeholder="••••••••" />
            </div>
            {error && <p className="text-red-400 text-xs bg-red-900/30 border border-red-800/30 rounded-lg px-3 py-2.5">{error}</p>}
            <button onClick={handle} disabled={loading}
              className="w-full py-3.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 disabled:opacity-60 text-white font-bold text-sm tracking-wide transition-colors flex items-center justify-center gap-2">
              {loading ? <><Spinner size="sm" /> Signing in…</> : "Sign In"}
            </button>
          </div>
          <div className="text-center pt-1">
            <span className="text-slate-500 text-sm">Don't have a store? </span>
            <button onClick={onSignup} className="text-emerald-400 font-semibold text-sm hover:text-emerald-300 transition-colors">Start free trial →</button>
          </div>
        </div>
      </div>
    </div>
  );
}
