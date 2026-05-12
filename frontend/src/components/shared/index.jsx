// src/components/shared/index.jsx
import { useEffect } from "react";

// ── Toast ─────────────────────────────────────────────────────────────────────
export function Toast({ message, type = "success", onDone }) {
  useEffect(() => { const t = setTimeout(onDone, 3500); return () => clearTimeout(t); }, [onDone]);
  const bg = { success:"bg-emerald-500", error:"bg-red-500", warning:"bg-amber-500", info:"bg-slate-700" }[type] || "bg-slate-700";
  return (
    <div className={`fixed top-4 left-1/2 -translate-x-1/2 z-[200] flex items-center gap-2.5 px-5 py-3 rounded-xl shadow-2xl text-white text-sm font-semibold ${bg} animate-slide-down pointer-events-none`}>
      {type === "success" && "✓  "}{type === "error" && "✕  "}{type === "warning" && "⚠  "}{message}
    </div>
  );
}

export function useToastState() {
  const [toast, setToast] = [null, () => {}];
}

// ── Spinner ───────────────────────────────────────────────────────────────────
export function Spinner({ size = "md", className = "" }) {
  const s = { sm:"w-4 h-4 border-2", md:"w-6 h-6 border-2", lg:"w-10 h-10 border-[3px]" }[size];
  return <div className={`${s} border-current border-t-transparent rounded-full animate-spin opacity-60 ${className}`} />;
}

// ── Modal ─────────────────────────────────────────────────────────────────────
export function Modal({ title, children, onClose, size = "md" }) {
  const w = { sm:"max-w-sm", md:"max-w-lg", lg:"max-w-2xl", xl:"max-w-4xl" }[size];
  useEffect(() => {
    const h = (e) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [onClose]);
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm" onClick={onClose}>
      <div className={`bg-white rounded-2xl w-full ${w} shadow-2xl overflow-hidden`} onClick={e => e.stopPropagation()}>
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-100">
          <h3 className="font-bold text-slate-800 text-lg font-serif">{title}</h3>
          <button onClick={onClose} className="w-7 h-7 text-slate-400 hover:text-slate-700 transition-colors"><XIcon /></button>
        </div>
        <div className="p-6 overflow-y-auto max-h-[80vh]">{children}</div>
      </div>
    </div>
  );
}

// ── Button ────────────────────────────────────────────────────────────────────
export function Button({ variant = "primary", size = "md", loading = false, className = "", children, ...props }) {
  const v = {
    primary:   "bg-emerald-500 hover:bg-emerald-600 text-white shadow-sm shadow-emerald-200",
    secondary: "bg-slate-800 hover:bg-slate-700 text-white",
    outline:   "border border-slate-200 text-slate-600 hover:bg-slate-50",
    danger:    "bg-red-500 hover:bg-red-600 text-white",
    ghost:     "text-slate-500 hover:text-slate-800 hover:bg-slate-100",
    upgrade:   "bg-gradient-to-r from-amber-400 to-orange-500 hover:from-amber-500 hover:to-orange-600 text-white shadow-sm",
  }[variant];
  const s = { sm:"px-3 py-1.5 text-xs", md:"px-4 py-2.5 text-sm", lg:"px-6 py-3.5 text-base" }[size];
  return (
    <button className={`inline-flex items-center justify-center gap-2 font-bold rounded-xl transition-all disabled:opacity-50 disabled:cursor-not-allowed active:scale-[0.98] ${v} ${s} ${className}`}
      disabled={loading || props.disabled} {...props}>
      {loading && <Spinner size="sm" />}{children}
    </button>
  );
}

// ── Input / Select ────────────────────────────────────────────────────────────
export function Input({ error, className = "", ...props }) {
  return <input className={`w-full px-4 py-2.5 rounded-xl border text-sm bg-white focus:outline-none focus:ring-2 focus:ring-emerald-400 transition-all ${error ? "border-red-300" : "border-slate-200"} ${className}`} {...props} />;
}
export function Select({ children, className = "", ...props }) {
  return <select className={`w-full px-4 py-2.5 rounded-xl border border-slate-200 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-emerald-400 cursor-pointer ${className}`} {...props}>{children}</select>;
}
export function FormField({ label, error, hint, children }) {
  return (
    <div>
      {label && <label className="text-xs font-semibold text-slate-500 uppercase tracking-wider block mb-1.5">{label}</label>}
      {children}
      {hint  && !error && <p className="text-xs text-slate-400 mt-1">{hint}</p>}
      {error && <p className="text-xs text-red-500 mt-1">{error}</p>}
    </div>
  );
}

// ── Confirm Dialog ────────────────────────────────────────────────────────────
export function ConfirmDialog({ title, message, onConfirm, onCancel, danger = true }) {
  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm">
      <div className="bg-white rounded-2xl w-full max-w-sm p-6 shadow-2xl text-center space-y-4">
        <div className="text-4xl">{danger ? "🗑️" : "⚠️"}</div>
        <div><h3 className="font-bold text-slate-800 text-lg">{title}</h3>
          {message && <p className="text-slate-500 text-sm mt-1">{message}</p>}</div>
        <div className="flex gap-3">
          <Button variant="outline" className="flex-1" onClick={onCancel}>Cancel</Button>
          <Button variant={danger ? "danger" : "primary"} className="flex-1" onClick={onConfirm}>{danger ? "Delete" : "Confirm"}</Button>
        </div>
      </div>
    </div>
  );
}

// ── Trial Banner ──────────────────────────────────────────────────────────────
export function TrialBanner({ daysLeft, onUpgrade }) {
  if (daysLeft <= 0) return null;
  const urgent = daysLeft <= 3;
  return (
    <div className={`px-4 py-2.5 flex items-center justify-between text-sm ${urgent ? "bg-red-500" : "bg-amber-400"}`}>
      <span className="font-semibold text-white">
        {urgent ? "⚠️" : "🎉"} {daysLeft} day{daysLeft !== 1 ? "s" : ""} left in your free trial
      </span>
      <button onClick={onUpgrade} className="bg-white text-slate-800 font-bold px-3 py-1 rounded-lg text-xs hover:bg-slate-100 transition-colors">
        Upgrade Now
      </button>
    </div>
  );
}

// ── Plan badge ────────────────────────────────────────────────────────────────
export function PlanBadge({ plan }) {
  const styles = {
    starter:    "bg-slate-100 text-slate-600",
    growth:     "bg-blue-100 text-blue-700",
    enterprise: "bg-purple-100 text-purple-700",
  };
  return <span className={`text-xs font-bold px-2.5 py-1 rounded-full uppercase tracking-wide ${styles[plan] || styles.starter}`}>{plan}</span>;
}

// ── Upgrade Gate ──────────────────────────────────────────────────────────────
export function UpgradeGate({ feature, plan, onUpgrade, children }) {
  return (
    <div className="relative">
      <div className="opacity-30 pointer-events-none select-none">{children}</div>
      <div className="absolute inset-0 flex items-center justify-center bg-white/80 rounded-xl">
        <div className="text-center p-6">
          <div className="text-3xl mb-2">🔒</div>
          <p className="font-bold text-slate-800 text-sm">{feature} requires {plan} plan</p>
          <Button variant="upgrade" size="sm" className="mt-3" onClick={onUpgrade}>Upgrade to unlock</Button>
        </div>
      </div>
    </div>
  );
}

// ── Empty State ───────────────────────────────────────────────────────────────
export function EmptyState({ icon, title, subtitle, action }) {
  return (
    <div className="flex flex-col items-center justify-center py-16 text-center px-4">
      <div className="text-5xl mb-4">{icon}</div>
      <h3 className="font-bold text-slate-700 text-lg">{title}</h3>
      {subtitle && <p className="text-slate-400 text-sm mt-1">{subtitle}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

// ── Category Badge ────────────────────────────────────────────────────────────
const CAT_COLORS = {
  Dairy:"bg-blue-50 text-blue-700", Bakery:"bg-amber-50 text-amber-700",
  Meat:"bg-red-50 text-red-700", Seafood:"bg-cyan-50 text-cyan-700",
  Produce:"bg-lime-50 text-lime-700", Pantry:"bg-orange-50 text-orange-700",
  Beverages:"bg-purple-50 text-purple-700", Frozen:"bg-sky-50 text-sky-700",
  Snacks:"bg-pink-50 text-pink-700", Other:"bg-slate-100 text-slate-600",
};
export function CategoryBadge({ category }) {
  return <span className={`text-xs font-semibold px-2.5 py-1 rounded-full ${CAT_COLORS[category] || CAT_COLORS.Other}`}>{category}</span>;
}

// ── Icons ─────────────────────────────────────────────────────────────────────
const icon = (d) => ({ className = "w-5 h-5" } = {}) => (
  <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" dangerouslySetInnerHTML={{ __html: d }} />
);

export const TagIcon       = icon('<path d="M20.59 13.41l-7.17 7.17a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82z"/><line x1="7" y1="7" x2="7.01" y2="7"/>');
export const ScanIcon      = icon('<path d="M3 7V5a2 2 0 0 1 2-2h2M17 3h2a2 2 0 0 1 2 2v2M21 17v2a2 2 0 0 1-2 2h-2M7 21H5a2 2 0 0 1-2-2v-2"/><line x1="7" y1="12" x2="7" y2="12"/><line x1="12" y1="12" x2="17" y2="12"/>');
export const SearchIcon    = icon('<circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>');
export const PlusIcon      = icon('<line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>');
export const EditIcon      = icon('<path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/>');
export const TrashIcon     = icon('<polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/>');
export const UploadIcon    = icon('<polyline points="16 16 12 12 8 16"/><line x1="12" y1="12" x2="12" y2="21"/><path d="M20.39 18.39A5 5 0 0 0 18 9h-1.26A8 8 0 1 0 3 16.3"/>');
export const LogOutIcon    = icon('<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/>');
export const ChevronLeft   = icon('<polyline points="15 18 9 12 15 6"/>');
export const UsersIcon     = icon('<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>');
export const CreditCardIcon= icon('<rect x="1" y="4" width="22" height="16" rx="2" ry="2"/><line x1="1" y1="10" x2="23" y2="10"/>');
export const SettingsIcon  = icon('<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>');
export const ActivityIcon  = icon('<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/>');
export const PackageIcon   = icon('<line x1="16.5" y1="9.4" x2="7.5" y2="4.21"/><path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><polyline points="3.27 6.96 12 12.01 20.73 6.96"/><line x1="12" y1="22.08" x2="12" y2="12"/>');
export const XIcon = ({ className = "w-5 h-5" } = {}) => (
  <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
);
export const CheckIcon = ({ className = "w-5 h-5" } = {}) => (
  <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><polyline points="20 6 9 17 4 12"/></svg>
);
export const CameraIcon = ({ className = "w-5 h-5" } = {}) => (
  <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/></svg>
);
