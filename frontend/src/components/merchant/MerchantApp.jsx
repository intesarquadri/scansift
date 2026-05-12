// src/components/merchant/MerchantApp.jsx
// Full merchant dashboard — subscription-aware, multi-tab
import { useState, useEffect, useCallback, useMemo } from "react";
import { useAuth } from "../../hooks/useAuth";
import { itemsApi, storeApi } from "../../api/client";
import {
  Toast, Button, Modal, FormField, Input, Select, ConfirmDialog,
  TrialBanner, PlanBadge, UpgradeGate, EmptyState, CategoryBadge, Spinner,
  TagIcon, ScanIcon, SearchIcon, PlusIcon, EditIcon, TrashIcon, UploadIcon,
  LogOutIcon, UsersIcon, CreditCardIcon, SettingsIcon, ActivityIcon, CheckIcon, XIcon, CameraIcon
} from "../shared";
import { fmt, CATEGORIES, parseCSVText, sampleCSV } from "../../utils/format";
import BarcodeScanner from "../shared/BarcodeScanner";

const TABS = [
  { id: "inventory", label: "Inventory",   icon: "📦" },
  { id: "audit",     label: "Audit Log",   icon: "📋", feature: "audit_log" },
  { id: "team",      label: "Team",        icon: "👥", role: ["owner"] },
  { id: "billing",   label: "Billing",     icon: "💳", role: ["owner"] },
  { id: "settings",  label: "Settings",    icon: "⚙️",  role: ["owner"] },
];

export default function MerchantApp() {
  const { token, user, store, sub, logout, isTrialing, trialDays, hasFeature, planName } = useAuth();
  const [tab,     setTab]     = useState("inventory");
  const [toast,   setToast]   = useState(null);
  const [modal,   setModal]   = useState(null);

  const showToast = (message, type = "success") => setToast({ message, type });
  const openUpgrade = () => setTab("billing");

  return (
    <div className="min-h-screen bg-slate-100 flex flex-col" style={{ fontFamily: "'DM Sans', sans-serif" }}>
      {toast && <Toast message={toast.message} type={toast.type} onDone={() => setToast(null)} />}

      {/* Trial banner */}
      {isTrialing && <TrialBanner daysLeft={trialDays} onUpgrade={openUpgrade} />}

      {/* Topbar */}
      <header className="bg-white border-b border-slate-200 px-4 sm:px-6 py-3 flex items-center justify-between sticky top-0 z-20 shadow-sm">
        <div className="flex items-center gap-3">
          <span className="text-xl">🏷️</span>
          <div>
            <span className="font-black text-slate-900 text-base font-serif leading-none">{store?.name || "Scansift"}</span>
            <div className="flex items-center gap-1.5 mt-0.5">
              <PlanBadge plan={planName} />
              {isTrialing && <span className="text-xs text-amber-600 font-semibold">{trialDays}d trial</span>}
            </div>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs text-slate-500 hidden sm:block">{user?.name || user?.email}</span>
          <button onClick={() => setModal("password")} className="text-slate-400 hover:text-slate-700 p-2 rounded-lg hover:bg-slate-100 transition-colors" title="Change Password">🔑</button>
          <button onClick={logout} className="flex items-center gap-1.5 text-slate-500 hover:text-slate-800 text-sm font-semibold transition-colors px-3 py-1.5 rounded-lg hover:bg-slate-100">
            <LogOutIcon className="w-4 h-4" /><span className="hidden sm:block">Logout</span>
          </button>
        </div>
      </header>

      {/* Tab bar */}
      <div className="bg-white border-b border-slate-200 px-4 sm:px-6">
        <div className="flex gap-1 overflow-x-auto">
          {TABS.filter(t => !t.role || t.role.includes(user?.role)).map(t => {
            const locked = t.feature && !hasFeature(t.feature);
            return (
              <button key={t.id} onClick={() => setTab(t.id)}
                className={`flex items-center gap-1.5 px-4 py-3 text-sm font-semibold border-b-2 whitespace-nowrap transition-colors ${
                  tab === t.id ? "border-emerald-500 text-emerald-700" : "border-transparent text-slate-500 hover:text-slate-800"}`}>
                {t.icon} {t.label}
                {locked && <span className="text-xs">🔒</span>}
              </button>
            );
          })}
        </div>
      </div>

      {/* Tab content */}
      <div className="flex-1 max-w-7xl mx-auto w-full px-4 sm:px-6 py-6">
        {tab === "inventory" && <InventoryTab token={token} showToast={showToast} onUpgrade={openUpgrade} />}
        {tab === "audit"     && (
          hasFeature("audit_log")
            ? <AuditTab token={token} />
            : <UpgradeGate feature="Audit Log" plan="Growth" onUpgrade={openUpgrade}><AuditTab token={token} /></UpgradeGate>
        )}
        {tab === "team"    && user?.role === "owner" && <TeamTab token={token} showToast={showToast} />}
        {tab === "billing" && user?.role === "owner" && <BillingTab token={token} showToast={showToast} />}
        {tab === "settings"&& user?.role === "owner" && <SettingsTab token={token} showToast={showToast} />}
      </div>

      {modal === "password" && (
        <ChangePasswordModal token={token} onClose={() => setModal(null)} onSuccess={msg => { showToast(msg); setModal(null); }} />
      )}
    </div>
  );
}

// ── Inventory Tab ─────────────────────────────────────────────────────────────
function InventoryTab({ token, showToast, onUpgrade }) {
  const [items,    setItems]    = useState([]);
  const [stats,    setStats]    = useState(null);
  const [loading,  setLoading]  = useState(true);
  const [search,   setSearch]   = useState("");
  const [category, setCategory] = useState("All");
  const [editingId,setEditingId]= useState(null);
  const [editVal,  setEditVal]  = useState({});
  const [modal,    setModal]    = useState(null);
  const [deleting, setDeleting] = useState(null);
  const [savingId, setSavingId] = useState(null);
  const { store } = useAuth();

  const load = useCallback(async () => {
    try {
      setLoading(true);
      const [itemsData, statsData] = await Promise.all([itemsApi.list(token), itemsApi.stats(token)]);
      setItems(itemsData.items); setStats(statsData);
    } catch {} finally { setLoading(false); }
  }, [token]);

  useEffect(() => { load(); }, [load]);

  const filtered = useMemo(() => {
    const q = search.toLowerCase();
    return items.filter(i =>
      (!q || i.name.toLowerCase().includes(q) || i.barcode_id.includes(q) || i.category.toLowerCase().includes(q)) &&
      (category === "All" || i.category === category)
    );
  }, [items, search, category]);

  const saveEdit = async (barcode_id) => {
    setSavingId(barcode_id);
    try {
      const price = parseFloat(editVal.price);
      if (isNaN(price) || price < 0) return;
      await itemsApi.update(token, barcode_id, { name: editVal.name, price, category: editVal.category, unit: editVal.unit, compare_price: editVal.compare_price ? parseFloat(editVal.compare_price) : null });
      await load(); setEditingId(null); showToast("Item updated!");
    } catch (e) {
      if (e.code === "ITEM_LIMIT_REACHED") { showToast("Item limit reached — upgrade your plan", "warning"); onUpgrade(); }
      else showToast(e.message, "error");
    } finally { setSavingId(null); }
  };

  const handleDelete = async () => {
    try { await itemsApi.delete(token, deleting); await load(); setDeleting(null); showToast("Item deleted", "warning"); }
    catch (e) { showToast(e.message, "error"); }
  };

  const handleCreate = async (item) => {
    try { await itemsApi.create(token, item); await load(); setModal(null); showToast("Item added!"); }
    catch (e) {
      if (e.code === "ITEM_LIMIT_REACHED") { showToast("Item limit reached — upgrade your plan", "warning"); setModal(null); onUpgrade(); }
      else throw e;
    }
  };

  const handleCsv = async (file) => {
    try { const r = await itemsApi.csvUpload(token, file); await load(); setModal(null); showToast(`${r.imported} items imported!`); }
    catch (e) { throw e; }
  };

  const scanUrl = store?.slug ? `${window.location.origin}/scan/${store.slug}` : "";

  return (
    <div className="space-y-5">
      {/* Stats */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        {[
          { label:"Total Products", value: stats?.total ?? "—",          color:"text-slate-800" },
          { label:"Categories",     value: stats?.categories ?? "—",     color:"text-blue-600"  },
          { label:"Avg. Price",     value: stats ? fmt.price(stats.avg_price) : "—", color:"text-emerald-600" },
          { label:"Updated Today",  value: stats?.updated_today ?? "—",  color:"text-amber-600" },
        ].map(s => (
          <div key={s.label} className="bg-white rounded-xl p-4 border border-slate-100 shadow-sm">
            <div className={`text-2xl font-black ${s.color}`}>{s.value}</div>
            <div className="text-xs text-slate-400 font-medium mt-0.5">{s.label}</div>
          </div>
        ))}
      </div>

      {/* Scanner QR link */}
      {scanUrl && (
        <div className="bg-emerald-50 border border-emerald-200 rounded-xl px-4 py-3 flex items-center justify-between">
          <div>
            <p className="text-xs font-semibold text-emerald-800 uppercase tracking-wide">Customer Scanner URL</p>
            <p className="text-sm text-emerald-700 font-mono mt-0.5">{scanUrl}</p>
          </div>
          <button onClick={() => { navigator.clipboard.writeText(scanUrl); showToast("URL copied!"); }}
            className="text-xs font-bold text-emerald-700 bg-white border border-emerald-300 px-3 py-1.5 rounded-lg hover:bg-emerald-50 transition-colors">
            Copy
          </button>
        </div>
      )}

      {/* Toolbar */}
      <div className="bg-white rounded-2xl border border-slate-100 shadow-sm p-4">
        <div className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <SearchIcon className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
            <input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search products, barcodes…"
              className="w-full pl-9 pr-4 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-400" />
          </div>
          <select value={category} onChange={e => setCategory(e.target.value)}
            className="px-3 py-2.5 rounded-xl border border-slate-200 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-emerald-400">
            <option value="All">All Categories</option>
            {CATEGORIES.map(c => <option key={c}>{c}</option>)}
          </select>
          <div className="flex gap-2">
            <Button variant="outline" onClick={() => setModal("csv")}><UploadIcon className="w-4 h-4" /><span className="hidden sm:inline">CSV</span></Button>
            <Button variant="primary" onClick={() => setModal("add")}><PlusIcon className="w-4 h-4" /> Add Item</Button>
          </div>
        </div>
      </div>

      {/* Table */}
      <div className="bg-white rounded-2xl border border-slate-100 shadow-sm overflow-hidden">
        {loading && !items.length ? (
          <div className="flex justify-center py-20"><Spinner size="lg" /></div>
        ) : filtered.length === 0 ? (
          <EmptyState icon="📦" title="No products yet" subtitle="Add your first product or import a CSV." action={<Button variant="primary" onClick={() => setModal("add")}>Add First Item</Button>} />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-100 bg-slate-50/80">
                  {["Barcode","Name","Category","Price","Was","Unit","Updated",""].map(h => (
                    <th key={h} className="text-left px-4 py-3 text-xs font-semibold text-slate-400 uppercase tracking-wider whitespace-nowrap">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {filtered.map(item => {
                  const isEditing = editingId === item.barcode_id;
                  const isSaving  = savingId  === item.barcode_id;
                  return (
                    <tr key={item.barcode_id} className={`border-b border-slate-50 transition-colors ${isEditing ? "bg-emerald-50/50" : "hover:bg-slate-50/60"}`}>
                      <td className="px-4 py-3"><span className="font-mono text-xs text-slate-400 bg-slate-100 px-2 py-1 rounded">{item.barcode_id}</span></td>
                      <td className="px-4 py-3 min-w-[160px]">
                        {isEditing
                          ? <input value={editVal.name} onChange={e => setEditVal(v=>({...v,name:e.target.value}))} className="border border-emerald-300 rounded-lg px-2 py-1 text-sm w-full focus:outline-none focus:ring-1 focus:ring-emerald-400" />
                          : <span className="font-semibold text-slate-800">{item.name}</span>}
                      </td>
                      <td className="px-4 py-3">
                        {isEditing
                          ? <select value={editVal.category} onChange={e => setEditVal(v=>({...v,category:e.target.value}))} className="border border-emerald-300 rounded-lg px-2 py-1 text-sm focus:outline-none bg-white">{CATEGORIES.map(c=><option key={c}>{c}</option>)}</select>
                          : <CategoryBadge category={item.category} />}
                      </td>
                      <td className="px-4 py-3">
                        {isEditing
                          ? <div className="flex items-center gap-1"><span className="text-slate-400">$</span><input type="number" step="0.01" min="0" value={editVal.price} onChange={e=>setEditVal(v=>({...v,price:e.target.value}))} className="border border-emerald-300 rounded-lg px-2 py-1 text-sm w-20 focus:outline-none" /></div>
                          : <span className="font-black text-emerald-600">{fmt.price(item.price)}</span>}
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-400">
                        {isEditing
                          ? <div className="flex items-center gap-1"><span className="text-slate-400">$</span><input type="number" step="0.01" min="0" value={editVal.compare_price||""} placeholder="—" onChange={e=>setEditVal(v=>({...v,compare_price:e.target.value}))} className="border border-emerald-300 rounded-lg px-2 py-1 text-sm w-16 focus:outline-none" /></div>
                          : item.compare_price ? <span className="line-through text-slate-300">{fmt.price(item.compare_price)}</span> : "—"}
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-400">
                        {isEditing
                          ? <input value={editVal.unit||""} placeholder="e.g. 2L" onChange={e=>setEditVal(v=>({...v,unit:e.target.value}))} className="border border-emerald-300 rounded-lg px-2 py-1 text-sm w-14 focus:outline-none" />
                          : item.unit || "—"}
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-400 whitespace-nowrap">{fmt.timeAgo(item.last_updated)}</td>
                      <td className="px-4 py-3">
                        {isEditing ? (
                          <div className="flex gap-1">
                            <button onClick={() => saveEdit(item.barcode_id)} disabled={isSaving} className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-emerald-500 hover:bg-emerald-600 text-white text-xs font-bold disabled:opacity-60">
                              {isSaving ? <Spinner size="sm" /> : <CheckIcon className="w-3.5 h-3.5" />} Save
                            </button>
                            <button onClick={() => setEditingId(null)} className="px-2.5 py-1.5 rounded-lg bg-slate-200 hover:bg-slate-300 text-slate-600 text-xs font-bold">✕</button>
                          </div>
                        ) : (
                          <div className="flex gap-1">
                            <button onClick={() => { setEditingId(item.barcode_id); setEditVal({name:item.name,price:String(item.price),category:item.category,unit:item.unit||"",compare_price:item.compare_price||""}); }}
                              className="w-7 h-7 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-500 flex items-center justify-center"><EditIcon className="w-3.5 h-3.5" /></button>
                            <button onClick={() => setDeleting(item.barcode_id)}
                              className="w-7 h-7 rounded-lg bg-red-50 hover:bg-red-100 text-red-400 flex items-center justify-center"><TrashIcon className="w-3.5 h-3.5" /></button>
                          </div>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {modal === "add"  && <AddItemModal onClose={() => setModal(null)} onSave={handleCreate} />}
      {modal === "csv"  && <CsvModal    onClose={() => setModal(null)} onImport={handleCsv} />}
      {deleting         && <ConfirmDialog title="Delete this item?" message="This cannot be undone." onConfirm={handleDelete} onCancel={() => setDeleting(null)} />}
    </div>
  );
}

// ── Audit Tab ─────────────────────────────────────────────────────────────────
function AuditTab({ token }) {
  const [log, setLog] = useState([]);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    itemsApi.audit(token).then(d => setLog(d.log)).catch(()=>{}).finally(()=>setLoading(false));
  }, [token]);
  const ACTION_LABELS = { price_update:"Price Update", create:"Created", delete:"Deleted", bulk_import:"Bulk Import" };
  return (
    <div className="bg-white rounded-2xl border border-slate-100 shadow-sm overflow-hidden">
      <div className="px-5 py-4 border-b border-slate-100"><h2 className="font-bold text-slate-700">Price Change Audit Log</h2></div>
      {loading ? <div className="flex justify-center py-16"><Spinner size="lg" /></div> : log.length === 0 ? (
        <EmptyState icon="📋" title="No changes yet" subtitle="Price changes will appear here." />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead><tr className="border-b border-slate-100 bg-slate-50">
              {["When","User","Product","Old Price","New Price","Action"].map(h=><th key={h} className="text-left px-4 py-3 text-xs font-semibold text-slate-400 uppercase tracking-wider whitespace-nowrap">{h}</th>)}
            </tr></thead>
            <tbody>
              {log.map(entry => (
                <tr key={entry.id} className="border-b border-slate-50 hover:bg-slate-50/60">
                  <td className="px-4 py-3 text-xs text-slate-400 whitespace-nowrap">{fmt.timeAgo(entry.created_at)}</td>
                  <td className="px-4 py-3 text-xs text-slate-600">{entry.user_email}</td>
                  <td className="px-4 py-3 font-medium text-slate-800 max-w-[180px] truncate">{entry.item_name}</td>
                  <td className="px-4 py-3 text-slate-400 line-through">{entry.old_price != null ? fmt.price(entry.old_price) : "—"}</td>
                  <td className="px-4 py-3 font-bold text-emerald-600">{fmt.price(entry.new_price)}</td>
                  <td className="px-4 py-3"><span className="text-xs bg-slate-100 text-slate-600 px-2 py-1 rounded-full font-medium">{ACTION_LABELS[entry.action]||entry.action}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

// ── Team Tab ──────────────────────────────────────────────────────────────────
function TeamTab({ token, showToast }) {
  const [team, setTeam]   = useState([]);
  const [modal, setModal] = useState(false);
  const [form, setForm]   = useState({ email:"", password:"", role:"staff", name:"" });
  const [errors, setErrors] = useState({});
  const [loading, setLoading] = useState(false);

  useEffect(() => { storeApi.team(token).then(d => setTeam(d.users)).catch(()=>{}); }, [token]);

  const invite = async () => {
    const e = {};
    if (!form.email) e.email = "Required";
    if (form.password.length < 8) e.password = "Minimum 8 characters";
    if (Object.keys(e).length) { setErrors(e); return; }
    setLoading(true);
    try {
      await storeApi.inviteUser(token, form);
      const d = await storeApi.team(token); setTeam(d.users);
      setModal(false); setForm({ email:"", password:"", role:"staff", name:"" }); showToast("Team member added!");
    } catch (e2) { showToast(e2.message, "error"); }
    finally { setLoading(false); }
  };

  return (
    <div className="space-y-4">
      <div className="flex justify-between items-center">
        <h2 className="font-bold text-slate-800 text-lg font-serif">Team Members</h2>
        <Button variant="primary" onClick={() => setModal(true)}><PlusIcon className="w-4 h-4" /> Invite</Button>
      </div>
      <div className="bg-white rounded-2xl border border-slate-100 shadow-sm overflow-hidden">
        {team.map(u => (
          <div key={u.id} className="flex items-center justify-between px-5 py-4 border-b border-slate-50 last:border-0">
            <div>
              <div className="font-semibold text-slate-800">{u.name || u.email}</div>
              <div className="text-xs text-slate-400">{u.email} · Last login: {u.last_login ? fmt.timeAgo(u.last_login) : "Never"}</div>
            </div>
            <span className={`text-xs font-bold px-2.5 py-1 rounded-full ${u.role === "owner" ? "bg-purple-100 text-purple-700" : u.role === "manager" ? "bg-blue-100 text-blue-700" : "bg-slate-100 text-slate-600"}`}>{u.role}</span>
          </div>
        ))}
        {team.length === 0 && <EmptyState icon="👥" title="Just you for now" subtitle="Invite staff to help manage inventory." />}
      </div>
      {modal && (
        <Modal title="Invite Team Member" onClose={() => setModal(false)} size="sm">
          <div className="space-y-4">
            <FormField label="Name" error={errors.name}><Input value={form.name} onChange={e => setForm(f=>({...f,name:e.target.value}))} placeholder="Jane Smith" /></FormField>
            <FormField label="Email" error={errors.email}><Input type="email" value={form.email} onChange={e => { setForm(f=>({...f,email:e.target.value})); setErrors(v=>({...v,email:undefined})); }} placeholder="staff@store.com" error={errors.email} /></FormField>
            <FormField label="Temporary Password" error={errors.password}><Input type="password" value={form.password} onChange={e => { setForm(f=>({...f,password:e.target.value})); setErrors(v=>({...v,password:undefined})); }} placeholder="Minimum 8 characters" error={errors.password} /></FormField>
            <FormField label="Role">
              <select value={form.role} onChange={e => setForm(f=>({...f,role:e.target.value}))} className="w-full px-4 py-2.5 rounded-xl border border-slate-200 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-emerald-400">
                <option value="staff">Staff — view & edit items</option>
                <option value="manager">Manager — + CSV import, delete items</option>
                <option value="owner">Owner — full access</option>
              </select>
            </FormField>
            <div className="flex gap-3 pt-1">
              <Button variant="outline" className="flex-1" onClick={() => setModal(false)}>Cancel</Button>
              <Button variant="primary" className="flex-1" loading={loading} onClick={invite}>Invite</Button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
}

// ── Billing Tab ───────────────────────────────────────────────────────────────
function BillingTab({ token, showToast }) {
  const { sub, planName, refreshMe } = useAuth();
  const [invoices, setInvoices] = useState([]);
  const [upgrading, setUpgrading] = useState(false);
  const PLANS_UI = [
    { key:"starter",    name:"Starter",    price:29,  items:"500",     users:"2" },
    { key:"growth",     name:"Growth",     price:79,  items:"5,000",   users:"10" },
    { key:"enterprise", name:"Enterprise", price:199, items:"Unlimited",users:"Unlimited" },
  ];

  useEffect(() => { storeApi.invoices(token).then(d => setInvoices(d.invoices)).catch(()=>{}); }, [token]);

  const upgrade = async (plan) => {
    setUpgrading(plan);
    try {
      await storeApi.upgrade(token, plan);
      await refreshMe();
      showToast(`Upgraded to ${plan}!`);
    } catch (e) { showToast(e.message, "error"); }
    finally { setUpgrading(false); }
  };

  return (
    <div className="space-y-6 max-w-3xl">
      <h2 className="font-bold text-slate-800 text-lg font-serif">Plan & Billing</h2>
      <div className="grid sm:grid-cols-3 gap-4">
        {PLANS_UI.map(plan => (
          <div key={plan.key} className={`rounded-2xl border-2 p-5 ${plan.key === planName ? "border-emerald-500 bg-emerald-50" : "border-slate-200 bg-white"}`}>
            {plan.key === planName && <div className="text-xs font-bold text-emerald-700 mb-2 uppercase tracking-wide">✓ Current Plan</div>}
            <h3 className="font-black text-slate-900">{plan.name}</h3>
            <div className="text-2xl font-black mt-1 mb-3">${plan.price}<span className="text-sm font-normal text-slate-400">/mo</span></div>
            <div className="text-xs text-slate-500 space-y-1 mb-4">
              <div>📦 {plan.items} products</div>
              <div>👥 {plan.users} users</div>
            </div>
            {plan.key !== planName && (
              <Button variant="primary" size="sm" className="w-full" loading={upgrading === plan.key} onClick={() => upgrade(plan.key)}>
                Switch to {plan.name}
              </Button>
            )}
          </div>
        ))}
      </div>
      {invoices.length > 0 && (
        <div className="bg-white rounded-2xl border border-slate-100 shadow-sm overflow-hidden">
          <div className="px-5 py-3.5 border-b border-slate-100"><h3 className="font-bold text-slate-700">Invoice History</h3></div>
          {invoices.map(inv => (
            <div key={inv.id} className="flex items-center justify-between px-5 py-3 border-b border-slate-50 last:border-0">
              <div><div className="text-sm font-semibold text-slate-700 capitalize">{inv.plan} plan</div>
                <div className="text-xs text-slate-400">{fmt.date(inv.period_start)} → {fmt.date(inv.period_end)}</div></div>
              <div className="text-right">
                <div className="font-bold text-slate-800">{fmt.price(inv.amount)}</div>
                <span className={`text-xs font-semibold ${inv.status === "paid" ? "text-emerald-600" : "text-amber-600"}`}>{inv.status}</span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// ── Settings Tab ──────────────────────────────────────────────────────────────
function SettingsTab({ token, showToast }) {
  const { store, refreshMe } = useAuth();
  const [form, setForm] = useState({ name: store?.name || "", phone: store?.phone || "", address: store?.address || "" });
  const [saving, setSaving] = useState(false);
  const save = async () => {
    setSaving(true);
    try { await storeApi.update(token, form); await refreshMe(); showToast("Settings saved!"); }
    catch (e) { showToast(e.message, "error"); }
    finally { setSaving(false); }
  };
  return (
    <div className="space-y-5 max-w-lg">
      <h2 className="font-bold text-slate-800 text-lg font-serif">Store Settings</h2>
      <div className="bg-white rounded-2xl border border-slate-100 shadow-sm p-6 space-y-4">
        <FormField label="Store Name"><Input value={form.name} onChange={e => setForm(f=>({...f,name:e.target.value}))} /></FormField>
        <FormField label="Phone"><Input value={form.phone} onChange={e => setForm(f=>({...f,phone:e.target.value}))} placeholder="+61 400 000 000" /></FormField>
        <FormField label="Address"><Input value={form.address} onChange={e => setForm(f=>({...f,address:e.target.value}))} placeholder="123 Main St, Sydney NSW 2000" /></FormField>
        <Button variant="primary" loading={saving} onClick={save}>Save Changes</Button>
      </div>
    </div>
  );
}

// ── Add Item Modal ────────────────────────────────────────────────────────────
function AddItemModal({ onClose, onSave }) {
  const [form, setForm]   = useState({ barcode_id:"", name:"", price:"", category:"Dairy", unit:"", compare_price:"" });
  const [scanning, setScan] = useState(false);
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);
  const set = (k,v) => { setForm(f=>({...f,[k]:v})); setErrors(e=>({...e,[k]:undefined})); };
  const submit = async () => {
    const e = {};
    if (!form.barcode_id) e.barcode_id = "Required";
    if (!form.name)       e.name       = "Required";
    if (!form.price || isNaN(form.price) || +form.price < 0) e.price = "Valid price required";
    if (Object.keys(e).length) { setErrors(e); return; }
    setSaving(true);
    try { await onSave({ ...form, price: parseFloat(form.price), compare_price: form.compare_price ? parseFloat(form.compare_price) : null }); }
    catch (e2) { if (e2.fields) setErrors(e2.fields); else throw e2; }
    finally { setSaving(false); }
  };
  return (
    <Modal title="Add New Item" onClose={onClose}>
      {scanning ? (
        <div className="space-y-4">
          <BarcodeScanner onScan={code => { set("barcode_id", code); setScan(false); }} onClose={() => setScan(false)} />
          <Button variant="outline" className="w-full" onClick={() => setScan(false)}>Cancel Scan</Button>
        </div>
      ) : (
        <div className="space-y-4">
          <FormField label="Barcode ID" error={errors.barcode_id}>
            <div className="flex gap-2">
              <Input value={form.barcode_id} onChange={e=>set("barcode_id",e.target.value)} placeholder="e.g. 5901234123457" error={errors.barcode_id} className="flex-1" />
              <Button variant="secondary" onClick={() => setScan(true)}><CameraIcon className="w-4 h-4" /> Scan</Button>
            </div>
          </FormField>
          <FormField label="Product Name" error={errors.name}><Input value={form.name} onChange={e=>set("name",e.target.value)} placeholder="e.g. Full Cream Milk 2L" error={errors.name} /></FormField>
          <div className="grid grid-cols-2 gap-3">
            <FormField label="Price ($)" error={errors.price}>
              <div className="relative"><span className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400">$</span>
                <Input type="number" step="0.01" min="0" value={form.price} onChange={e=>set("price",e.target.value)} placeholder="0.00" error={errors.price} className="pl-7" /></div>
            </FormField>
            <FormField label="Compare Price ($)" hint="Strike-through 'was' price">
              <div className="relative"><span className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400">$</span>
                <Input type="number" step="0.01" min="0" value={form.compare_price} onChange={e=>set("compare_price",e.target.value)} placeholder="0.00" className="pl-7" /></div>
            </FormField>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <FormField label="Category"><Select value={form.category} onChange={e=>set("category",e.target.value)}>{CATEGORIES.map(c=><option key={c}>{c}</option>)}</Select></FormField>
            <FormField label="Unit" hint="e.g. 2L, 500g, ea"><Input value={form.unit} onChange={e=>set("unit",e.target.value)} placeholder="e.g. 2L" /></FormField>
          </div>
          <div className="flex gap-3 pt-1">
            <Button variant="outline" className="flex-1" onClick={onClose}>Cancel</Button>
            <Button variant="primary" className="flex-1" loading={saving} onClick={submit}>Add Item</Button>
          </div>
        </div>
      )}
    </Modal>
  );
}

// ── CSV Modal ─────────────────────────────────────────────────────────────────
function CsvModal({ onClose, onImport }) {
  const [file, setFile]     = useState(null);
  const [preview, setPreview] = useState([]);
  const [error, setError]   = useState(null);
  const [loading, setLoading] = useState(false);
  const fileRef = React.useRef ? React.useRef() : { current: null };

  const handleFile = (f) => {
    setFile(f); setError(null); setPreview([]);
    const r = new FileReader();
    r.onload = e => { try { setPreview(parseCSVText(e.target.result).slice(0,5)); } catch(err) { setError(err.message); } };
    r.readAsText(f);
  };
  const submit = async () => {
    if (!file || error) return; setLoading(true);
    try { await onImport(file); } catch(e) { setError(e.message); } finally { setLoading(false); }
  };
  const dlSample = () => { const b = new Blob([sampleCSV],{type:"text/csv"}); const u=URL.createObjectURL(b); const a=document.createElement("a"); a.href=u; a.download="scansift_template.csv"; a.click(); };
  return (
    <Modal title="Bulk CSV Import" onClose={onClose} size="lg">
      <div className="space-y-4">
        <div className="bg-slate-50 rounded-xl p-4 border border-slate-100">
          <p className="text-sm font-semibold text-slate-700 mb-1">Required columns: <code className="text-xs bg-white border border-slate-200 px-1.5 py-0.5 rounded">barcode_id, name, price</code></p>
          <p className="text-xs text-slate-500">Optional: category, unit, sku, compare_price</p>
          <button onClick={dlSample} className="text-emerald-600 text-xs font-semibold hover:underline mt-1">↓ Download template</button>
        </div>
        <div onClick={() => fileRef.current?.click()} onDrop={e=>{e.preventDefault();handleFile(e.dataTransfer.files[0]);}} onDragOver={e=>e.preventDefault()}
          className={`border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-all ${file?"border-emerald-300 bg-emerald-50":"border-slate-300 hover:border-emerald-400 hover:bg-slate-50"}`}>
          <UploadIcon className={`w-10 h-10 mx-auto mb-3 transition-colors ${file?"text-emerald-400":"text-slate-300"}`} />
          <p className="text-sm font-medium text-slate-500">{file ? `✓ ${file.name}` : "Click or drag & drop CSV"}</p>
          <input ref={fileRef} type="file" accept=".csv" onChange={e=>handleFile(e.target.files[0])} className="hidden" />
        </div>
        {error && <p className="text-xs text-red-600 bg-red-50 border border-red-200 rounded-lg px-3 py-2">❌ {error}</p>}
        {preview.length > 0 && (
          <div className="overflow-x-auto rounded-xl border border-slate-200 text-xs">
            <table className="w-full"><thead className="bg-slate-50 border-b border-slate-200"><tr>{["Barcode","Name","Price","Category"].map(h=><th key={h} className="text-left px-3 py-2 text-slate-500 font-semibold">{h}</th>)}</tr></thead>
              <tbody>{preview.map((r,i)=><tr key={i} className="border-t border-slate-100"><td className="px-3 py-2 font-mono text-slate-400">{r.barcode_id}</td><td className="px-3 py-2">{r.name}</td><td className="px-3 py-2 text-emerald-600 font-bold">{fmt.price(r.price)}</td><td className="px-3 py-2">{r.category}</td></tr>)}</tbody>
            </table>
          </div>
        )}
        <div className="flex gap-3 pt-1">
          <Button variant="outline" className="flex-1" onClick={onClose}>Cancel</Button>
          <Button variant="primary" className="flex-1" disabled={!file||!!error||!preview.length} loading={loading} onClick={submit}>Import All Rows</Button>
        </div>
      </div>
    </Modal>
  );
}

// ── Change Password Modal ─────────────────────────────────────────────────────
function ChangePasswordModal({ token, onClose, onSuccess }) {
  const [form, setForm] = useState({ current_password:"", new_password:"", confirm:"" });
  const [errors, setErrors] = useState({});
  const [loading, setLoading] = useState(false);
  const set = (k,v) => { setForm(f=>({...f,[k]:v})); setErrors(e=>({...e,[k]:undefined,api:undefined})); };
  const submit = async () => {
    const e = {};
    if (!form.current_password) e.current_password = "Required";
    if (form.new_password.length < 8) e.new_password = "Minimum 8 characters";
    if (form.new_password !== form.confirm) e.confirm = "Passwords do not match";
    if (Object.keys(e).length) { setErrors(e); return; }
    setLoading(true);
    try {
      const { authApi } = await import("../../api/client");
      await authApi.changePassword(token, { current_password: form.current_password, new_password: form.new_password });
      onSuccess("Password changed successfully!");
    } catch(err) { setErrors(e => ({...e, api: err.message})); }
    finally { setLoading(false); }
  };
  return (
    <Modal title="Change Password" onClose={onClose} size="sm">
      <div className="space-y-4">
        <FormField label="Current Password" error={errors.current_password}><Input type="password" value={form.current_password} onChange={e=>set("current_password",e.target.value)} placeholder="••••••••" /></FormField>
        <FormField label="New Password" error={errors.new_password}><Input type="password" value={form.new_password} onChange={e=>set("new_password",e.target.value)} placeholder="Minimum 8 characters" /></FormField>
        <FormField label="Confirm New Password" error={errors.confirm}><Input type="password" value={form.confirm} onChange={e=>set("confirm",e.target.value)} onKeyDown={e=>e.key==="Enter"&&submit()} /></FormField>
        {errors.api && <p className="text-xs text-red-600 bg-red-50 border border-red-200 rounded-lg px-3 py-2">{errors.api}</p>}
        <div className="flex gap-3 pt-1"><Button variant="outline" className="flex-1" onClick={onClose}>Cancel</Button><Button variant="primary" className="flex-1" loading={loading} onClick={submit}>Update Password</Button></div>
      </div>
    </Modal>
  );
}
