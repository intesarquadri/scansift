// src/components/shared/BarcodeScanner.jsx
//
// Real barcode scanning with a three-tier strategy:
//   1. Native BarcodeDetector API  — Chrome/Edge (fastest, no extra JS)
//   2. ZXing-js (CDN)              — Firefox, Safari iOS (full fallback)
//   3. Manual entry                — All browsers, no camera
//
// ZXing-js is loaded lazily from jsDelivr CDN only when BarcodeDetector
// is unavailable, so Chrome/Edge users pay zero extra bundle cost.

import { useState, useEffect, useRef, useCallback } from "react";

// ── Capability detection ──────────────────────────────────────────────────────
const NATIVE_SUPPORTED =
  typeof window !== "undefined" && "BarcodeDetector" in window;

// ── ZXing loader (lazy, singleton) ───────────────────────────────────────────
let _zxingPromise = null;
function loadZXing() {
  if (_zxingPromise) return _zxingPromise;
  _zxingPromise = new Promise((resolve, reject) => {
    if (window.ZXing) { resolve(window.ZXing); return; }
    const script = document.createElement("script");
    script.src =
      "https://cdn.jsdelivr.net/npm/@zxing/browser@0.1.5/umd/index.min.js";
    script.onload  = () => resolve(window.ZXing);
    script.onerror = () => reject(new Error("Failed to load ZXing"));
    document.head.appendChild(script);
  });
  return _zxingPromise;
}

// ── Animated scan-line overlay ────────────────────────────────────────────────
function ScanOverlay({ scanning }) {
  const [lineY, setLineY] = useState(30);
  const dirRef  = useRef(1);
  const animRef = useRef(null);

  useEffect(() => {
    if (!scanning) return;
    const tick = () => {
      setLineY(y => {
        const n = y + dirRef.current * 0.8;
        if (n >= 75) dirRef.current = -1;
        if (n <= 25) dirRef.current =  1;
        return n;
      });
      animRef.current = requestAnimationFrame(tick);
    };
    animRef.current = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(animRef.current);
  }, [scanning]);

  return (
    <div className="absolute inset-0 pointer-events-none">
      {[
        ["top-5 left-5",    "border-t-2 border-l-2"],
        ["top-5 right-5",   "border-t-2 border-r-2"],
        ["bottom-5 left-5", "border-b-2 border-l-2"],
        ["bottom-5 right-5","border-b-2 border-r-2"],
      ].map(([pos, b], i) => (
        <div key={i} className={`absolute ${pos} w-8 h-8 ${b} border-emerald-400 rounded-sm`} />
      ))}
      {scanning && (
        <div
          className="absolute left-8 right-8 h-0.5 bg-emerald-400 shadow-[0_0_10px_3px_rgba(52,211,153,.5)]"
          style={{ top: `${lineY}%`, transition: "none" }}
        />
      )}
      {scanning && (
        <div className="absolute top-3 left-3 flex items-center gap-1.5 bg-black/50 rounded-full px-2.5 py-1">
          <div className="w-1.5 h-1.5 rounded-full bg-red-500 animate-pulse" />
          <span className="text-white text-xs font-bold tracking-widest">LIVE</span>
        </div>
      )}
    </div>
  );
}

// ── Main component ────────────────────────────────────────────────────────────
export default function BarcodeScanner({
  onScan,
  onClose,
  label = "Align barcode within frame",
}) {
  const videoRef  = useRef(null);
  const streamRef = useRef(null);
  const rafRef    = useRef(null);
  const zxingRef  = useRef(null);

  const [mode,    setMode]    = useState("idle");   // idle|starting|scanning|error
  const [manual,  setManual]  = useState("");
  const [error,   setError]   = useState(null);
  const [backend, setBackend] = useState(null);     // "native"|"zxing"

  // ── Stop camera ─────────────────────────────────────────────────────────────
  const stopCamera = useCallback(() => {
    cancelAnimationFrame(rafRef.current);
    if (streamRef.current) {
      streamRef.current.getTracks().forEach(t => t.stop());
      streamRef.current = null;
    }
    if (zxingRef.current) {
      try { zxingRef.current.reset(); } catch (_) {}
      zxingRef.current = null;
    }
  }, []);

  useEffect(() => () => stopCamera(), [stopCamera]);

  // ── Start camera ─────────────────────────────────────────────────────────────
  const startCamera = useCallback(async () => {
    setMode("starting");
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment", width: { ideal: 1280 }, height: { ideal: 720 } },
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }

      if (NATIVE_SUPPORTED) {
        // Strategy 1: Native BarcodeDetector (Chrome, Edge, Samsung Internet)
        const detector = new window.BarcodeDetector({
          formats: ["ean_13", "ean_8", "upc_a", "upc_e", "code_128", "code_39", "qr_code"],
        });
        setBackend("native");
        setMode("scanning");
        const scan = async () => {
          if (!videoRef.current || videoRef.current.readyState < 2) {
            rafRef.current = requestAnimationFrame(scan);
            return;
          }
          try {
            const barcodes = await detector.detect(videoRef.current);
            if (barcodes.length > 0) {
              stopCamera();
              onScan(barcodes[0].rawValue);
              return;
            }
          } catch (_) {}
          rafRef.current = requestAnimationFrame(scan);
        };
        rafRef.current = requestAnimationFrame(scan);
      } else {
        // Strategy 2: ZXing-js fallback (Firefox, Safari, iOS WebKit)
        const ZXing = await loadZXing();
        const reader = new ZXing.BrowserMultiFormatReader();
        zxingRef.current = reader;
        setBackend("zxing");
        setMode("scanning");
        reader.decodeFromVideoElement(videoRef.current, (result, err) => {
          if (result) {
            stopCamera();
            onScan(result.getText());
          }
          // err fires every frame when no barcode is visible — intentionally ignored
        });
      }
    } catch (err) {
      stopCamera();
      if (err.name === "NotAllowedError") {
        setError("Camera permission denied. Please allow camera access and try again.");
      } else if (err.name === "NotFoundError") {
        setError("No camera found on this device.");
      } else {
        setError(`Camera error: ${err.message}`);
      }
      setMode("error");
    }
  }, [onScan, stopCamera]);

  // ── Manual entry ─────────────────────────────────────────────────────────────
  const handleManual = () => {
    const c = manual.trim();
    if (c.length >= 6) { onScan(c); }
    else { setError("Enter at least 6 characters"); }
  };

  // ── Demo (dev only) ───────────────────────────────────────────────────────
  const handleDemo = () => {
    const demos = ["5901234123457","4006381333931","9310015508509","9300633700018","0000000000000"];
    onScan(demos[Math.floor(Math.random() * demos.length)]);
  };

  const cameraActive = mode === "scanning" || mode === "starting";

  return (
    <div className="flex flex-col gap-4">
      {/* Viewport */}
      <div className="relative rounded-2xl overflow-hidden bg-slate-900 aspect-[4/3]">
        <div
          className="absolute inset-0 opacity-10"
          style={{
            backgroundImage:
              "repeating-linear-gradient(0deg,transparent,transparent 24px,rgba(255,255,255,.12) 24px,rgba(255,255,255,.12) 25px)," +
              "repeating-linear-gradient(90deg,transparent,transparent 24px,rgba(255,255,255,.12) 24px,rgba(255,255,255,.12) 25px)",
          }}
        />
        <video
          ref={videoRef}
          muted
          playsInline
          className={`absolute inset-0 w-full h-full object-cover transition-opacity ${cameraActive ? "opacity-100" : "opacity-0"}`}
        />
        <ScanOverlay scanning={mode === "scanning"} />
        <div className="absolute bottom-3 inset-x-0 text-center text-xs text-emerald-300 font-medium">
          {mode === "starting" ? "Starting camera…" : label}
        </div>
        {mode === "scanning" && backend && (
          <div className="absolute top-3 right-3 bg-black/50 rounded-full px-2 py-0.5">
            <span className="text-white text-[10px] font-mono">
              {backend === "native" ? "BarcodeDetector" : "ZXing"}
            </span>
          </div>
        )}
      </div>

      {/* Error message */}
      {error && (
        <div className="bg-red-50 border border-red-200 rounded-xl px-4 py-3 text-xs text-red-700">
          {error}
        </div>
      )}

      {/* Compatibility notice for non-native browsers */}
      {!NATIVE_SUPPORTED && mode === "idle" && (
        <div className="bg-blue-50 border border-blue-200 rounded-xl px-4 py-3 text-xs text-blue-800">
          <strong>Note:</strong> Your browser will use ZXing-js for barcode scanning (Firefox / Safari compatible).
        </div>
      )}

      {/* Camera button */}
      {!cameraActive ? (
        <button
          onClick={startCamera}
          className="w-full py-3.5 rounded-xl bg-emerald-500 hover:bg-emerald-600 text-white font-bold text-sm transition-colors flex items-center justify-center gap-2 shadow-md shadow-emerald-200"
        >
          📷 Start Camera Scan
        </button>
      ) : (
        <button
          onClick={() => { stopCamera(); setMode("idle"); }}
          className="w-full py-3.5 rounded-xl bg-slate-600 hover:bg-slate-700 text-white font-bold text-sm transition-colors"
        >
          ✕ Stop Camera
        </button>
      )}

      {/* Demo button — visible in dev mode only */}
      {import.meta.env.DEV && (
        <button
          onClick={handleDemo}
          className="w-full py-2.5 rounded-xl bg-amber-100 hover:bg-amber-200 text-amber-800 font-semibold text-xs transition-colors border border-amber-200"
        >
          🧪 Simulate a Scan (dev only)
        </button>
      )}

      {/* Manual entry */}
      <div className="flex gap-2">
        <input
          value={manual}
          onChange={e => { setManual(e.target.value); setError(null); }}
          onKeyDown={e => e.key === "Enter" && handleManual()}
          placeholder="Or enter barcode manually…"
          className="flex-1 px-4 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-400 bg-white"
        />
        <button
          onClick={handleManual}
          className="px-4 py-2.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-white text-sm font-bold transition-colors"
        >
          Go
        </button>
      </div>
    </div>
  );
}
