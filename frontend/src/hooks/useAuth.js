// src/hooks/useAuth.js
import { createContext, useContext, useState, useCallback } from "react";
import { authApi, ApiError } from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem("ps_token"));
  const [user,  setUser]  = useState(() => { try { return JSON.parse(localStorage.getItem("ps_user")); } catch { return null; } });
  const [store, setStore] = useState(() => { try { return JSON.parse(localStorage.getItem("ps_store")); } catch { return null; } });
  const [sub,   setSub]   = useState(() => { try { return JSON.parse(localStorage.getItem("ps_sub")); }   catch { return null; } });
  const [loading, setLoading] = useState(false);
  const [error,   setError]   = useState(null);

  const _persist = (token, user, store, sub) => {
    localStorage.setItem("ps_token", token);
    localStorage.setItem("ps_user",  JSON.stringify(user));
    localStorage.setItem("ps_store", JSON.stringify(store));
    localStorage.setItem("ps_sub",   JSON.stringify(sub));
    setToken(token); setUser(user); setStore(store); setSub(sub);
  };

  const login = useCallback(async (email, password) => {
    setLoading(true); setError(null);
    try {
      const d = await authApi.login(email, password);
      _persist(d.token, d.user, { id: d.store_id }, d.subscription);
      return d;
    } catch (e) { setError(e.message); throw e; }
    finally { setLoading(false); }
  }, []);

  const register = useCallback(async (formData) => {
    setLoading(true); setError(null);
    try {
      const d = await authApi.register(formData);
      _persist(d.token, d.user, d.store, d.subscription);
      return d;
    } catch (e) { setError(e.message); throw e; }
    finally { setLoading(false); }
  }, []);

  const logout = useCallback(() => {
    ["ps_token","ps_user","ps_store","ps_sub"].forEach(k => localStorage.removeItem(k));
    setToken(null); setUser(null); setStore(null); setSub(null);
  }, []);

  const refreshMe = useCallback(async () => {
    if (!token) return;
    try {
      const d = await authApi.me(token);
      _persist(token, d.user, d.store, d.subscription);
    } catch {}
  }, [token]);

  const clearError = useCallback(() => setError(null), []);

  const isTrialing      = sub?.status === "trialing";
  const trialDays       = sub?.trial_days_remaining ?? 0;
  const planName        = sub?.plan ?? "starter";
  const isSubscribed    = sub?.status === "active" || isTrialing;
  const hasFeature      = (f) => sub?.limits?.features?.includes(f) ?? false;

  return (
    <AuthContext.Provider value={{
      token, user, store, sub, loading, error,
      login, register, logout, refreshMe, clearError,
      isAuthenticated: !!token,
      isTrialing, trialDays, planName, isSubscribed, hasFeature,
    }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
