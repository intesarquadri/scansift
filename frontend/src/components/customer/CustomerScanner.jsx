// src/components/customer/CustomerScanner.jsx
// Public-facing scanner scoped to a store slug: /scan/:slug
import { useState, useCallback, useEffect } from "react";
import { itemsApi } from "../../api/client";
import { Spinner } from "../shared";
import BarcodeScanner from "../shared/BarcodeScanner";

const fmt = {
  price: (n) => `$${Number(n).toFixed(2)}`,
  timeAgo: (iso) => {
    const diff = Date.now() - new Date(iso).getTime();
    const mins = Math.floor(diff / 60000);
    if (mins < 1) return "Just now";
    if (mins < 60) return `${mins}m ago`;
    const hrs = Math.floor(mins / 60);
    if (hrs < 24) return `${hrs}h ago`;
    return `${Math.floor(hrs / 24)}d ago`;
  },
  date: (iso) => new Date(iso).toLocaleDateString("en-AU", { day:"numeric", month:"short", year:"numeric", hour:"2-digit", minute:"2-digit" }),
};

const VIEWS = { HOME: "home", SCANNING: "scanning", RESULT: "result" };

export default function CustomerScanner({ slug }) {
  const [view,    setView]    = useState(VIEWS.HOME);
  const [loading, setLoading] = useState(false);
  const [result,  setResult]  = useState(null);
  const [storeName, setStoreName] = useState("");

  const handleScan = useCallback(async (barcode) => {
    setView(VIEWS.RESULT);
    setLoading(true);
    try {
      const data = await itemsApi.lookup(slug, barcode);
      setResult(data);
      if (data.store?.name) setStoreName(data.store.name);
    } catch (e) {
      if (e.status === 404) setResult({ found: false, barcode_id: barcode });
      else if (e.status === 503) setResult({ found: false, error: "Store temporarily unavailable" });
      else setResult({ found: false, barcode_id: barcode });
    } finally {
      setLoading(false);
    }
  }, [slug]);

  const reset = () => { setView(VIEWS.HOME); setResult(null); };

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      {/* Header */}
      <header className="bg-white border-b border-slate-100 px-5 py-4 flex items-center justify-between sticky top-0 z-10 shadow-sm">
        <div className="flex items-center gap-2.5 cursor-pointer" onClick={reset}>
          <span className="text-xl">🏷️</span>
          <div>
            <span className="font-black text-slate-900 text-base font-serif">Scansift</span>
            {storeName && <span className="text-xs text-slate-400 block leading-none mt-0.5">{storeName}</span>}
          </div>
        </div>
        <span className="text-xs font-semibold text-slate-400 bg-slate-100 px-2.5 py-1 rounded-full">Price Checker</span>
      </header>

      <main className="flex-1 flex flex-col items-center px-5 py-8 max-w-md mx-auto w-full">

        {/* HOME */}
        {view === VIEWS.HOME && (
          <div className="w-full flex flex-col items-center gap-8 animate-fade-in">
            <div className="text-center space-y-3 pt-4">
              <div className="w-20 h-20 mx-auto bg-emerald-50 rounded-3xl flex items-center justify-center border-2 border-emerald-100">
                <span className="text-4xl">🏷️</span>
              </div>
              <h1 className="text-3xl font-black text-slate-900 leading-tight font-serif">
                Check Any<br />Price Instantly
              </h1>
              <p className="text-slate-500 text-base max-w-xs mx-auto">
                Scan any product barcode to see the current price.
              </p>
            </div>

            <button
              onClick={() => setView(VIEWS.SCANNING)}
              className="w-full py-5 rounded-2xl bg-emerald-500 hover:bg-emerald-600 active:scale-[0.98] text-white font-black text-xl tracking-wide transition-all shadow-xl shadow-emerald-200 flex items-center justify-center gap-3">
              <span className="text-2xl">📷</span> Start Scanning
            </button>

            <div className="w-full grid grid-cols-3 gap-3 text-center">
              {[["Free","No login needed"],["Instant","Real-time prices"],["Any product","All barcodes"]].map(([h,s]) => (
                <div key={h} className="bg-white rounded-xl p-3 border border-slate-100 shadow-sm">
                  <div className="font-bold text-emerald-600 text-sm">{h}</div>
                  <div className="text-slate-400 text-xs mt-0.5">{s}</div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* SCANNING */}
        {view === VIEWS.SCANNING && (
          <div className="w-full space-y-4 animate-fade-in">
            <button onClick={reset} className="flex items-center gap-1 text-slate-500 text-sm font-semibold hover:text-slate-800 transition-colors">
              ← Back
            </button>
            <h2 className="text-2xl font-black text-slate-900 font-serif">Scan Barcode</h2>
            <BarcodeScanner onScan={handleScan} onClose={reset} label="Align barcode within frame" />
          </div>
        )}

        {/* RESULT */}
        {view === VIEWS.RESULT && (
          <div className="w-full animate-fade-in">
            <button onClick={() => setView(VIEWS.SCANNING)} className="flex items-center gap-1 text-slate-500 text-sm font-semibold hover:text-slate-800 transition-colors mb-6">
              ← Scan Again
            </button>

            {loading ? (
              <div className="flex flex-col items-center gap-4 py-20">
                <Spinner size="lg" />
                <p className="text-slate-500 text-sm font-medium">Looking up price…</p>
              </div>
            ) : result?.found ? (
              <FoundCard item={result.item} store={result.store} onScanAgain={() => setView(VIEWS.SCANNING)} />
            ) : (
              <NotFoundCard barcode={result?.barcode_id} error={result?.error} onScanAgain={() => setView(VIEWS.SCANNING)} />
            )}
          </div>
        )}
      </main>

      <footer className="text-center py-4 text-xs text-slate-300">
        Powered by <span className="font-semibold">Scansift</span> · Prices updated in real-time
      </footer>
    </div>
  );
}

function FoundCard({ item, store, onScanAgain }) {
  return (
    <div className="space-y-4">
      <div className="bg-white rounded-3xl border border-slate-100 shadow-xl overflow-hidden">
        <div className="bg-emerald-500 px-6 py-3 flex items-center justify-between">
          <span className="text-white/80 text-xs font-bold uppercase tracking-widest">{item.category}</span>
          <span className="bg-white/20 rounded-full px-3 py-0.5 text-white text-xs font-bold">✓ Price Found</span>
        </div>
        <div className="px-6 py-7 space-y-5">
          <div>
            <h2 className="text-xl font-bold text-slate-800 leading-snug">{item.name}</h2>
            {item.unit && <span className="text-xs text-slate-400">{item.unit}</span>}
            <p className="text-xs text-slate-400 font-mono mt-1">{item.barcode_id}</p>
          </div>

          {/* Price display */}
          <div className="flex items-end gap-3">
            <span className="text-6xl font-black text-emerald-500 leading-none font-serif tracking-tight">
              {store?.currency === "AUD" ? "" : store?.currency || ""}{Number(item.price).toFixed(2)}
            </span>
            {item.compare_price && item.compare_price > item.price && (
              <div className="pb-2">
                <div className="text-slate-300 line-through text-lg font-semibold">${Number(item.compare_price).toFixed(2)}</div>
                <div className="text-xs text-emerald-600 font-bold">
                  Save ${(item.compare_price - item.price).toFixed(2)}
                </div>
              </div>
            )}
          </div>

          <div className="flex items-center gap-2 pt-3 border-t border-slate-100">
            <div className="w-1.5 h-1.5 rounded-full bg-emerald-400 flex-shrink-0" />
            <span className="text-xs text-slate-400">
              Updated {fmt.timeAgo(item.last_updated)} · {fmt.date(item.last_updated)}
            </span>
          </div>
          {store?.name && (
            <p className="text-xs text-slate-400">{store.name}</p>
          )}
        </div>
      </div>
      <button onClick={onScanAgain}
        className="w-full py-4 rounded-2xl bg-slate-800 hover:bg-slate-700 text-white font-bold transition-colors flex items-center justify-center gap-2">
        <span>📷</span> Scan Another
      </button>
    </div>
  );
}

function NotFoundCard({ barcode, error, onScanAgain }) {
  return (
    <div className="space-y-4">
      <div className="bg-white rounded-3xl border border-slate-100 shadow-xl overflow-hidden">
        <div className="bg-amber-400 px-6 py-3">
          <span className="text-amber-900 text-xs font-bold uppercase tracking-widest">Price Unavailable</span>
        </div>
        <div className="px-6 py-10 text-center space-y-4">
          <div className="text-5xl">🏷️</div>
          <div>
            <h3 className="text-xl font-bold text-slate-800">
              {error || "Price Not Set"}
            </h3>
            <p className="text-slate-500 mt-1 text-sm">Ask a staff member for the current price.</p>
          </div>
          {barcode && (
            <div className="bg-slate-50 rounded-xl px-4 py-3">
              <p className="text-xs text-slate-400 font-mono">{barcode}</p>
            </div>
          )}
        </div>
      </div>
      <button onClick={onScanAgain}
        className="w-full py-4 rounded-2xl bg-slate-800 hover:bg-slate-700 text-white font-bold transition-colors flex items-center justify-center gap-2">
        <span>📷</span> Scan Another
      </button>
    </div>
  );
}
