// src/components/superadmin/SuperAdminApp.jsx
import { useState, useEffect, useCallback } from "react";
import { adminApi } from "../../api/client";
import { Button, Spinner, PlanBadge, Toast, ConfirmDialog } from "../shared";
import { fmt } from "../../utils/format";

export default function SuperAdminApp({ token, admin, onLogout }) {
  const [tab,    setTab]    = useState("overview");
  const [toast,  setToast]  = useState(null);
  const showToast = (msg, type="success") => setToast({ message: msg, type });

  return (
    <div className="min-h-screen bg-slate-900 flex flex-col" style={{ fontFamily: "'DM Sans', sans-serif" }}>
      {toast && <Toast message={toast.message} type={toast.type} onDone={() => setToast(null)} />}

      {/* Topbar */}
      <header className="bg-slate-800 border-b border-slate-700 px-6 py-3 flex items-center justify-between sticky top-0 z-20">
        <div className="flex items-center gap-3">
          <span className="text-xl">🏷️</span>
          <span className="font-black text-white text-lg font-serif">Scansift</span>
          <span className="bg-red-500 text-white text-xs font-bold px-2 py-0.5 rounded-full">ADMIN</span>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-slate-400 text-sm hidden sm:block">{admin?.email}</span>
          <button onClick={onLogout} className="text-slate-400 hover:text-white text-sm font-semibold px-3 py-1.5 rounded-lg hover:bg-slate-700 transition-colors">Logout</button>
        </div>
      </header>

      {/* Tab bar */}
      <div className="bg-slate-800 border-b border-slate-700 px-6">
        <div className="flex gap-1">
          {[{ id:"overview", label:"📊 Overview" }, { id:"stores", label:"🏪 Stores" }].map(t => (
            <button key={t.id} onClick={() => setTab(t.id)}
              className={`px-4 py-3 text-sm font-semibold border-b-2 transition-colors whitespace-nowrap ${
                tab === t.id ? "border-emerald-400 text-emerald-400" : "border-transparent text-slate-400 hover:text-white"}`}>
              {t.label}
            </button>
          ))}
        </div>
      </div>

      <div className="flex-1 max-w-7xl mx-auto w-full px-4 sm:px-6 py-6">
        {tab === "overview" && <OverviewTab token={token} />}
        {tab === "stores"   && <StoresTab   token={token} showToast={showToast} />}
      </div>
    </div>
  );
}

// ── Overview Tab ──────────────────────────────────────────────────────────────
function OverviewTab({ token }) {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    adminApi.stats(token)
      .then(d => setStats(d))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [token]);

  if (loading) return <div className="flex justify-center py-20"><Spinner size="lg" className="text-white" /></div>;
  if (!stats)  return <p className="text-slate-400">Failed to load stats</p>;

  const kpis = [
    { label: "Total Stores",    value: stats.stores_total,  color: "text-white" },
    { label: "Active Stores",   value: stats.stores_active, color: "text-emerald-400" },
    { label: "On Trial",        value: stats.stores_trial,  color: "text-amber-400" },
    { label: "Total Products",  value: stats.items_total.toLocaleString(), color: "text-blue-400" },
    { label: "MRR",             value: fmt.price(stats.mrr), color: "text-emerald-400" },
    { label: "ARR",             value: fmt.price(stats.arr), color: "text-emerald-300" },
  ];

  return (
    <div className="space-y-6">
      {/* KPI grid */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4">
        {kpis.map(k => (
          <div key={k.label} className="bg-slate-800 rounded-xl p-4 border border-slate-700">
            <div className={`text-2xl font-black ${k.color}`}>{k.value}</div>
            <div className="text-xs text-slate-400 font-medium mt-0.5">{k.label}</div>
          </div>
        ))}
      </div>

      {/* Plan breakdown */}
      <div className="bg-slate-800 rounded-2xl border border-slate-700 p-5">
        <h3 className="font-bold text-white mb-4 font-serif">Revenue by Plan</h3>
        <div className="grid sm:grid-cols-3 gap-4">
          {[
            { key:"starter",    price: 29,  color: "bg-slate-600" },
            { key:"growth",     price: 79,  color: "bg-blue-600" },
            { key:"enterprise", price: 199, color: "bg-purple-600" },
          ].map(plan => {
            const found = stats.plan_breakdown.find(p => p.plan === plan.key);
            const count = found?.count || 0;
            const mrr   = count * plan.price;
            return (
              <div key={plan.key} className="bg-slate-700/50 rounded-xl p-4">
                <div className="flex items-center gap-2 mb-2">
                  <div className={`w-2.5 h-2.5 rounded-full ${plan.color}`} />
                  <span className="text-white font-bold capitalize">{plan.key}</span>
                </div>
                <div className="text-2xl font-black text-white">{count} <span className="text-sm font-normal text-slate-400">stores</span></div>
                <div className="text-emerald-400 font-semibold text-sm">{fmt.price(mrr)}/mo</div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Recent stores */}
      <div className="bg-slate-800 rounded-2xl border border-slate-700 overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-700">
          <h3 className="font-bold text-white font-serif">Recent Sign-ups</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-700">
                {["Store", "Email", "Plan", "Status", "Joined"].map(h => (
                  <th key={h} className="text-left px-5 py-3 text-xs font-semibold text-slate-400 uppercase tracking-wider whitespace-nowrap">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {stats.recent_stores.map((s, i) => (
                <tr key={i} className="border-b border-slate-700/50 hover:bg-slate-700/30 transition-colors">
                  <td className="px-5 py-3 font-semibold text-white">{s.name}</td>
                  <td className="px-5 py-3 text-slate-400">{s.email}</td>
                  <td className="px-5 py-3"><PlanBadge plan={s.plan || "starter"} /></td>
                  <td className="px-5 py-3">
                    <span className={`text-xs font-bold px-2 py-0.5 rounded-full ${
                      s.status === "active" ? "bg-emerald-900/50 text-emerald-400" :
                      s.status === "trial"  ? "bg-amber-900/50 text-amber-400" :
                      "bg-red-900/50 text-red-400"}`}>{s.status}</span>
                  </td>
                  <td className="px-5 py-3 text-xs text-slate-400 whitespace-nowrap">{fmt.timeAgo(s.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

// ── Stores Tab ────────────────────────────────────────────────────────────────
function StoresTab({ token, showToast }) {
  const [stores,   setStores]   = useState([]);
  const [loading,  setLoading]  = useState(true);
  const [search,   setSearch]   = useState("");
  const [filter,   setFilter]   = useState("");
  const [selected, setSelected] = useState(null);
  const [confirm,  setConfirm]  = useState(null);
  const [actioning,setActioning]= useState(null);

  const load = useCallback(async () => {
    try {
      setLoading(true);
      const d = await adminApi.stores(token, filter ? { status: filter } : {});
      setStores(d.stores);
    } catch {} finally { setLoading(false); }
  }, [token, filter]);

  useEffect(() => { load(); }, [load]);

  const filtered = stores.filter(s =>
    !search || s.name.toLowerCase().includes(search.toLowerCase()) || s.email.includes(search)
  );

  const doAction = async (action, storeId, extra = {}) => {
    setActioning(storeId);
    try {
      if (action === "suspend")  await adminApi.suspendStore(token, storeId);
      if (action === "activate") await adminApi.activateStore(token, storeId);
      if (action === "plan")     await adminApi.changePlan(token, storeId, extra.plan);
      await load();
      showToast(`Store ${action}d successfully`);
    } catch (e) { showToast(e.message, "error"); }
    finally { setActioning(null); setConfirm(null); }
  };

  return (
    <div className="space-y-4">
      {/* Toolbar */}
      <div className="bg-slate-800 rounded-2xl border border-slate-700 p-4 flex flex-col sm:flex-row gap-3">
        <input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search stores…"
          className="flex-1 px-4 py-2.5 rounded-xl bg-slate-700 border border-slate-600 text-white text-sm focus:outline-none focus:ring-2 focus:ring-emerald-400 placeholder-slate-400" />
        <select value={filter} onChange={e => setFilter(e.target.value)}
          className="px-3 py-2.5 rounded-xl bg-slate-700 border border-slate-600 text-slate-300 text-sm focus:outline-none cursor-pointer">
          <option value="">All Statuses</option>
          <option value="trial">Trial</option>
          <option value="active">Active</option>
          <option value="suspended">Suspended</option>
        </select>
      </div>

      {/* Table */}
      <div className="bg-slate-800 rounded-2xl border border-slate-700 overflow-hidden">
        {loading ? (
          <div className="flex justify-center py-16"><Spinner size="lg" className="text-slate-400" /></div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-700">
                  {["Store","Slug","Email","Plan","Status","Joined","Actions"].map(h => (
                    <th key={h} className="text-left px-4 py-3 text-xs font-semibold text-slate-400 uppercase tracking-wider whitespace-nowrap">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {filtered.map(s => (
                  <tr key={s.id} className="border-b border-slate-700/50 hover:bg-slate-700/30 transition-colors">
                    <td className="px-4 py-3 font-semibold text-white">{s.name}</td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-400">{s.slug}</td>
                    <td className="px-4 py-3 text-slate-400 text-xs">{s.email}</td>
                    <td className="px-4 py-3">
                      <select value={s.plan || "starter"}
                        onChange={e => doAction("plan", s.id, { plan: e.target.value })}
                        className="bg-slate-700 border border-slate-600 rounded-lg px-2 py-1 text-xs text-slate-300 focus:outline-none cursor-pointer">
                        {["starter","growth","enterprise"].map(p => <option key={p} value={p}>{p}</option>)}
                      </select>
                    </td>
                    <td className="px-4 py-3">
                      <span className={`text-xs font-bold px-2 py-0.5 rounded-full ${
                        s.status === "active"    ? "bg-emerald-900/50 text-emerald-400" :
                        s.status === "trial"     ? "bg-amber-900/50 text-amber-400" :
                        s.status === "suspended" ? "bg-red-900/50 text-red-400" :
                        "bg-slate-700 text-slate-400"}`}>{s.status}</span>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-400 whitespace-nowrap">{fmt.timeAgo(s.created_at)}</td>
                    <td className="px-4 py-3">
                      {actioning === s.id ? <Spinner size="sm" className="text-slate-400" /> : (
                        <div className="flex gap-1.5">
                          {s.status !== "suspended" ? (
                            <button onClick={() => setConfirm({ action:"suspend", store: s })}
                              className="px-2 py-1 rounded-lg bg-red-900/40 hover:bg-red-900/70 text-red-400 text-xs font-bold transition-colors">
                              Suspend
                            </button>
                          ) : (
                            <button onClick={() => doAction("activate", s.id)}
                              className="px-2 py-1 rounded-lg bg-emerald-900/40 hover:bg-emerald-900/70 text-emerald-400 text-xs font-bold transition-colors">
                              Activate
                            </button>
                          )}
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {filtered.length === 0 && (
              <div className="text-center py-16 text-slate-400">No stores found</div>
            )}
          </div>
        )}
      </div>

      {confirm && (
        <ConfirmDialog
          title={`${confirm.action === "suspend" ? "Suspend" : "Activate"} "${confirm.store.name}"?`}
          message={confirm.action === "suspend" ? "The store and all its customers will lose access immediately." : "The store will be reactivated."}
          danger={confirm.action === "suspend"}
          onConfirm={() => doAction(confirm.action, confirm.store.id)}
          onCancel={() => setConfirm(null)}
        />
      )}
    </div>
  );
}
