// src/components/public/LandingPage.jsx
import { useState } from "react";
import { useAuth } from "../../hooks/useAuth";
import { Button, Spinner, FormField, Input } from "../shared";

const PLANS = [
  { key: "starter",    name: "Starter",    price: 29,  items: "500",    users: "2",   highlight: false,
    features: ["Barcode scanning", "CSV import", "Basic stats", "Email support"] },
  { key: "growth",     name: "Growth",     price: 79,  items: "5,000",  users: "10",  highlight: true,
    features: ["Everything in Starter", "Audit log", "Advanced stats", "API access", "Priority support"] },
  { key: "enterprise", name: "Enterprise", price: 199, items: "Unlimited", users: "Unlimited", highlight: false,
    features: ["Everything in Growth", "White-label", "Custom categories", "Dedicated support", "SLA guarantee"] },
];

export default function LandingPage({ onSignup, onLogin }) {
  const [showSignup, setShowSignup] = useState(false);
  const [selectedPlan, setSelectedPlan] = useState("starter");

  return (
    <div className="min-h-screen bg-white" style={{ fontFamily: "'DM Sans', sans-serif" }}>
      {/* Nav */}
      <nav className="border-b border-slate-100 px-6 py-4 flex items-center justify-between sticky top-0 bg-white/95 backdrop-blur-sm z-10">
        <div className="flex items-center gap-2">
          <span className="text-2xl">🏷️</span>
          <span className="font-black text-slate-900 text-xl font-serif">Scansift</span>
        </div>
        <div className="flex items-center gap-3">
          <button onClick={onLogin} className="text-slate-600 text-sm font-semibold hover:text-slate-900 transition-colors px-3 py-2">Sign In</button>
          <Button variant="primary" size="sm" onClick={() => setShowSignup(true)}>Start Free Trial</Button>
        </div>
      </nav>

      {/* Hero */}
      <section className="max-w-5xl mx-auto px-6 py-20 text-center">
        <div className="inline-flex items-center gap-2 bg-emerald-50 border border-emerald-200 rounded-full px-4 py-1.5 text-sm font-semibold text-emerald-700 mb-6">
          🎉 14-day free trial — no credit card required
        </div>
        <h1 className="text-5xl font-black text-slate-900 leading-tight font-serif mb-6">
          Your customers want to<br />know the price. Show them.
        </h1>
        <p className="text-xl text-slate-500 max-w-2xl mx-auto mb-10">
          Scansift lets shoppers check any price by scanning a barcode on their phone.
          You manage everything from a simple dashboard. No hardware. No app. No friction.
        </p>
        <div className="flex flex-col sm:flex-row gap-4 justify-center">
          <Button variant="primary" size="lg" onClick={() => setShowSignup(true)}>
            Start 14-day Free Trial →
          </Button>
          <button onClick={onLogin} className="text-slate-600 font-semibold text-base hover:text-slate-900 transition-colors py-3">
            Sign in to your store
          </button>
        </div>
        {/* Social proof */}
        <p className="text-slate-400 text-sm mt-8">Trusted by grocery stores across Australia · Setup in under 3 hours</p>
      </section>

      {/* How it works */}
      <section className="bg-slate-50 py-16">
        <div className="max-w-5xl mx-auto px-6">
          <h2 className="text-3xl font-black text-center text-slate-900 font-serif mb-12">How it works</h2>
          <div className="grid md:grid-cols-3 gap-8">
            {[
              { n:"1", title:"Sign up & load your products", desc:"Register your store, import your product catalogue via CSV. Takes under 10 minutes." },
              { n:"2", title:"Print a QR code for your store", desc:"Download and print the QR code. Place it at aisle ends or the store entrance." },
              { n:"3", title:"Customers scan and shop freely", desc:"Shoppers scan any barcode on their phone — no app install, no login required." },
            ].map(({ n, title, desc }) => (
              <div key={n} className="bg-white rounded-2xl p-6 border border-slate-100 shadow-sm">
                <div className="w-10 h-10 bg-emerald-500 rounded-xl flex items-center justify-center text-white font-black text-lg mb-4">{n}</div>
                <h3 className="font-bold text-slate-800 mb-2">{title}</h3>
                <p className="text-slate-500 text-sm leading-relaxed">{desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Pricing */}
      <section className="py-20 max-w-5xl mx-auto px-6" id="pricing">
        <h2 className="text-3xl font-black text-center text-slate-900 font-serif mb-4">Simple, honest pricing</h2>
        <p className="text-center text-slate-500 mb-12">All plans include a 14-day free trial. No credit card required to start.</p>
        <div className="grid md:grid-cols-3 gap-6">
          {PLANS.map(plan => (
            <div key={plan.key} className={`rounded-2xl border-2 p-6 ${plan.highlight ? "border-emerald-500 bg-emerald-50 relative" : "border-slate-200 bg-white"}`}>
              {plan.highlight && (
                <div className="absolute -top-3 left-1/2 -translate-x-1/2 bg-emerald-500 text-white text-xs font-bold px-3 py-1 rounded-full">Most Popular</div>
              )}
              <h3 className="font-black text-slate-900 text-lg">{plan.name}</h3>
              <div className="mt-2 mb-4">
                <span className="text-4xl font-black text-slate-900">${plan.price}</span>
                <span className="text-slate-500 text-sm">/month</span>
              </div>
              <div className="text-xs text-slate-500 mb-4 space-y-1">
                <div>📦 Up to <strong>{plan.items}</strong> products</div>
                <div>👥 Up to <strong>{plan.users}</strong> staff users</div>
              </div>
              <ul className="space-y-2 mb-6">
                {plan.features.map(f => (
                  <li key={f} className="flex items-center gap-2 text-sm text-slate-700">
                    <span className="text-emerald-500 font-bold">✓</span> {f}
                  </li>
                ))}
              </ul>
              <Button
                variant={plan.highlight ? "primary" : "outline"}
                className="w-full"
                onClick={() => { setSelectedPlan(plan.key); setShowSignup(true); }}>
                Start free trial
              </Button>
            </div>
          ))}
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-100 py-8 text-center text-slate-400 text-sm">
        <span className="font-bold text-slate-600 font-serif">🏷️ Scansift</span> · Built for Australian grocery retailers
        <span className="mx-3">·</span>
        <a href="mailto:hello@scansift.io" className="hover:text-emerald-600 transition-colors">hello@scansift.io</a>
      </footer>

      {/* Signup modal */}
      {showSignup && (
        <SignupModal
          defaultPlan={selectedPlan}
          onClose={() => setShowSignup(false)}
          onSuccess={onSignup}
        />
      )}
    </div>
  );
}

function SignupModal({ defaultPlan, onClose, onSuccess }) {
  const { register, loading, error, clearError } = useAuth();
  const [step, setStep] = useState(1); // 1=store info, 2=account
  const [form, setForm] = useState({
    store_name:"", slug:"", email:"", password:"", owner_name:"", plan: defaultPlan
  });
  const [errors, setErrors] = useState({});

  const set = (k, v) => {
    setForm(f => {
      const next = { ...f, [k]: v };
      if (k === "store_name" && !f.slug) {
        next.slug = v.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").substring(0, 40);
      }
      return next;
    });
    setErrors(e => ({ ...e, [k]: undefined }));
    clearError();
  };

  const handleSubmit = async () => {
    const e = {};
    if (!form.store_name) e.store_name   = "Required";
    if (!form.slug || form.slug.length < 3) e.slug = "Minimum 3 characters, lowercase";
    if (!form.email)    e.email          = "Required";
    if (!form.owner_name) e.owner_name   = "Required";
    if (form.password.length < 8) e.password = "Minimum 8 characters";
    if (Object.keys(e).length) { setErrors(e); return; }
    try {
      await register(form);
      onSuccess();
    } catch (err) {
      if (err.fields) setErrors(err.fields);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm">
      <div className="bg-white rounded-2xl w-full max-w-md shadow-2xl overflow-hidden">
        <div className="bg-emerald-600 px-6 py-5">
          <h2 className="text-white font-black text-xl font-serif">Start your free trial</h2>
          <p className="text-emerald-200 text-sm mt-1">14 days free · No credit card needed</p>
        </div>
        <div className="p-6 space-y-4">
          <FormField label="Store Name" error={errors.store_name}>
            <Input value={form.store_name} onChange={e => set("store_name", e.target.value)} placeholder="e.g. Fresh Mart Parramatta" error={errors.store_name} />
          </FormField>
          <FormField label="Store URL slug" error={errors.slug} hint={`Customers will scan via: /scan/${form.slug || "your-store"}`}>
            <div className="flex items-center border border-slate-200 rounded-xl overflow-hidden focus-within:ring-2 focus-within:ring-emerald-400">
              <span className="px-3 py-2.5 bg-slate-50 text-slate-400 text-sm border-r border-slate-200">/scan/</span>
              <input value={form.slug} onChange={e => set("slug", e.target.value.toLowerCase().replace(/[^a-z0-9-]/g,""))}
                className="flex-1 px-3 py-2.5 text-sm focus:outline-none" placeholder="fresh-mart-parramatta" />
            </div>
            {errors.slug && <p className="text-xs text-red-500 mt-1">{errors.slug}</p>}
          </FormField>
          <div className="grid grid-cols-2 gap-3">
            <FormField label="Your Name" error={errors.owner_name}>
              <Input value={form.owner_name} onChange={e => set("owner_name", e.target.value)} placeholder="Jane Smith" error={errors.owner_name} />
            </FormField>
            <FormField label="Plan">
              <select value={form.plan} onChange={e => set("plan", e.target.value)}
                className="w-full px-3 py-2.5 rounded-xl border border-slate-200 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-emerald-400">
                {PLANS.map(p => <option key={p.key} value={p.key}>{p.name} — ${p.price}/mo</option>)}
              </select>
            </FormField>
          </div>
          <FormField label="Email" error={errors.email}>
            <Input type="email" value={form.email} onChange={e => set("email", e.target.value)} placeholder="owner@yourstore.com" error={errors.email} />
          </FormField>
          <FormField label="Password" error={errors.password} hint="Minimum 8 characters">
            <Input type="password" value={form.password} onChange={e => set("password", e.target.value)} placeholder="••••••••" error={errors.password} onKeyDown={e => e.key === "Enter" && handleSubmit()} />
          </FormField>
          {error && <p className="text-xs text-red-600 bg-red-50 border border-red-200 rounded-lg px-3 py-2">{error}</p>}
          <div className="flex gap-3 pt-1">
            <Button variant="outline" className="flex-1" onClick={onClose}>Cancel</Button>
            <Button variant="primary" className="flex-1" loading={loading} onClick={handleSubmit}>Create Store →</Button>
          </div>
          <p className="text-xs text-slate-400 text-center">By signing up you agree to our Terms of Service</p>
        </div>
      </div>
    </div>
  );
}
