import React, { useEffect, useState } from "react";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  BarChart,
  Bar,
  Cell,
  ReferenceLine,
  CartesianGrid,
} from "recharts";
import { API } from "../api/client";
import { ModeBadge } from "../components/Badges";

export const ModelsPage: React.FC<{ onReset?: () => void }> = ({ onReset }) => {
  const [metrics, setMetrics] = useState<any>(null);
  const [toggles, setToggles] = useState<any>(null);
  const [resetting, setResetting] = useState(false);
  const [resetMsg, setResetMsg] = useState("");

  useEffect(() => {
    API.modelMetrics().then(setMetrics);
    API.getRuntimeToggles().then(setToggles);
  }, []);

  const flipToggle = async (k: string) => {
    if (!toggles) return;
    setToggles(await API.setRuntimeToggles({ [k]: !toggles[k] }));
  };

  if (!metrics) return <div className="py-12 text-center text-sm text-slate-500">Loading compliance report…</div>;

  const fairness = metrics.fairness_audit;
  const ds = metrics.dataset_summary;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold text-slate-900 tracking-tight">Risk Model & Compliance</h1>
        <p className="text-xs text-slate-500 mt-1">
          Model accuracy validation, fair lending audit, integration transparency, and system outage resilience controls.
        </p>
      </div>

      {/* Model Table + Fairness */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="card p-5 lg:col-span-2 space-y-3">
          <h2 className="text-sm font-semibold text-slate-900">Validation Performance (Hold-out Test Set: {ds.test_samples.toLocaleString()} cases)</h2>
          <table className="w-full text-xs">
            <thead className="bg-slate-50 text-slate-500 text-[11px] border-b border-slate-200">
              <tr>
                <th className="text-left px-3 py-2">Model</th>
                <th className="text-right px-3 py-2">ROC-AUC</th>
                <th className="text-right px-3 py-2">KS</th>
                <th className="text-right px-3 py-2">Gini</th>
                <th className="text-right px-3 py-2">Brier Score</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 tabular-nums">
              {metrics.models.map((m: any, i: number) => (
                <tr key={m.name} className={i === 0 ? "bg-emerald-50/40 font-medium" : ""}>
                  <td className="px-3 py-2.5 text-slate-900">{m.name}</td>
                  <td className="px-3 py-2.5 text-right">{m.roc_auc.toFixed(4)}</td>
                  <td className="px-3 py-2.5 text-right">{m.ks_pct.toFixed(2)}%</td>
                  <td className="px-3 py-2.5 text-right">{m.gini.toFixed(4)}</td>
                  <td className="px-3 py-2.5 text-right">{m.brier.toFixed(4)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="p-3 rounded-md bg-slate-50 border border-slate-200 text-[11px] text-slate-600 leading-relaxed">
            <strong>Data Disclosure:</strong> {ds.data_source_disclosure}
          </div>
        </div>

        <div className="card p-5 space-y-3">
          <h2 className="text-sm font-semibold text-slate-900">Fair Lending Audit</h2>
          <div className="text-3xl font-semibold text-emerald-700 tabular-nums">{fairness.disparate_impact_ratio}</div>
          <div className="text-xs text-emerald-800 font-medium">
            {fairness.passes_80pct_rule ? "Passes ≥ 0.80 Disparate Impact standard" : "Below threshold"}
          </div>
          <div className="space-y-2 text-xs pt-2 border-t border-slate-100">
            <div className="flex justify-between"><span className="text-slate-500">Female Approval Rate</span><strong className="tabular-nums">{fairness.female_approval_rate_pct}%</strong></div>
            <div className="flex justify-between"><span className="text-slate-500">Male Approval Rate</span><strong className="tabular-nums">{fairness.male_approval_rate_pct}%</strong></div>
            <div className="flex justify-between"><span className="text-slate-500">Excluded Attributes</span><span className="text-slate-700">{fairness.protected_attributes_excluded.join(", ")}</span></div>
          </div>
        </div>
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="card p-5">
          <h3 className="text-sm font-semibold text-slate-900 mb-1">ROC Curve Comparison</h3>
          <p className="text-xs text-slate-500 mb-3">Primary Scorecard vs Secondary Monotonic Model</p>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={metrics.roc_curve}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                <XAxis dataKey="fpr" tick={{ fontSize: 11, fill: "#64748b" }} />
                <YAxis tick={{ fontSize: 11, fill: "#64748b" }} />
                <Tooltip contentStyle={{ borderRadius: 6, border: "1px solid #e2e8f0", fontSize: 12 }} />
                <Line type="monotone" dataKey="scorecard_tpr" stroke="#B91C1C" strokeWidth={2} dot={false} name="Primary Scorecard" />
                <Line type="monotone" dataKey="challenger_tpr" stroke="#1e293b" strokeWidth={1.8} strokeDasharray="4 4" dot={false} name="Secondary Model" />
                <Line type="monotone" dataKey="random" stroke="#cbd5e1" strokeWidth={1} dot={false} name="Baseline" />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-5">
          <h3 className="text-sm font-semibold text-slate-900 mb-1">Top Risk Drivers (Model Weights)</h3>
          <p className="text-xs text-slate-500 mb-3">Red increases default risk · Green reduces default risk</p>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={metrics.feature_weights.slice(0, 10)} layout="vertical" margin={{ left: 120 }}>
                <XAxis type="number" tick={{ fontSize: 10, fill: "#64748b" }} />
                <YAxis type="category" dataKey="label" tick={{ fontSize: 10, fill: "#334155" }} width={150} />
                <Tooltip contentStyle={{ borderRadius: 6, border: "1px solid #e2e8f0", fontSize: 12 }} />
                <ReferenceLine x={0} stroke="#94a3b8" />
                <Bar dataKey="std_coef" name="Impact">
                  {metrics.feature_weights.slice(0, 10).map((f: any) => (
                    <Cell key={f.feature} fill={f.std_coef >= 0 ? "#b91c1c" : "#15803d"} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Transparency & Resilience */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="card p-5 space-y-2.5">
          <h3 className="text-sm font-semibold text-slate-900">System Components & Integration Status</h3>
          <div className="divide-y divide-slate-100 text-xs">
            {[
              { name: "Bank Statement PDF Parser & Balance Math Check", mode: "LIVE_ENGINE" },
              { name: "NHB/RBI Policy Engine & ₹10L Stamp Duty Rule", mode: "LIVE_ENGINE" },
              { name: "Credit Scorecard & Secondary Model Check", mode: "LIVE_ENGINE" },
              { name: "Duplicate Property & AML Watchlist Screening", mode: "LIVE_ENGINE" },
              { name: "Key Fact Statement & Decision Notice PDF Generation", mode: "LIVE_ENGINE" },
              { name: "Tamper-Evident Audit Ledger", mode: "LIVE_ENGINE" },
              { name: "Account Aggregator, Credit Bureau, CKYC, GSTN, CERSAI", mode: "SANDBOX_ADAPTER" },
              { name: "Vaultedge OCR & VideoCX Integration Hooks", mode: "SANDBOX_ADAPTER" },
            ].map((row) => (
              <div key={row.name} className="flex items-center justify-between gap-3 py-2">
                <span className="text-slate-700">{row.name}</span>
                <ModeBadge mode={row.mode} />
              </div>
            ))}
          </div>
        </div>

        <div className="card p-5 space-y-3">
          <h3 className="text-sm font-semibold text-slate-900">External Outage Fallback Tests</h3>
          <p className="text-xs text-slate-500">
            Temporarily simulate a third-party API failure to verify that applications route safely to manual review.
          </p>
          {toggles && (
            <div className="space-y-2.5 text-xs">
              {[
                { key: "simulate_bureau_timeout", title: "Credit Bureau Timeout", desc: "Routes application to manual review instead of auto-approving without a bureau report." },
                { key: "simulate_aa_fallback_pdf", title: "Account Aggregator Unavailable", desc: "Switches automatically to uploaded bank statement PDF analysis." },
                { key: "simulate_cersai_delay", title: "Slow Property Registry", desc: "Simulates network latency during CERSAI lien verification." },
              ].map((t) => (
                <button
                  key={t.key}
                  onClick={() => flipToggle(t.key)}
                  className={`w-full text-left p-3 rounded-md border flex items-center justify-between gap-3 transition-colors ${
                    toggles[t.key] ? "border-amber-300 bg-amber-50" : "border-slate-200 bg-white hover:bg-slate-50"
                  }`}
                >
                  <div>
                    <div className="font-medium text-slate-900">{t.title}</div>
                    <div className="text-[11px] text-slate-500">{t.desc}</div>
                  </div>
                  <span className={`px-2 py-0.5 rounded border text-[10px] font-semibold ${toggles[t.key] ? "bg-amber-100 text-amber-900 border-amber-300" : "bg-slate-50 text-slate-500 border-slate-200"}`}>
                    {toggles[t.key] ? "Active" : "Off"}
                  </span>
                </button>
              ))}
            </div>
          )}
          <div className="pt-3 border-t border-slate-100 flex flex-wrap items-center justify-between gap-2">
            <div>
              <div className="text-xs font-medium text-slate-800">Reset Sample Portfolio</div>
              <div className="text-[11px] text-slate-500">Restores 44 clean sample cases & 1 pending proposal before a presentation.</div>
            </div>
            <button
              type="button"
              disabled={resetting}
              onClick={async () => {
                setResetting(true);
                setResetMsg("");
                try {
                  const r = await API.resetDemoData();
                  setResetMsg(`Reset complete — ${r.seeded_applications} sample records restored.`);
                  if (onReset) onReset();
                } finally {
                  setResetting(false);
                }
              }}
              className="btn-secondary py-1.5 px-3"
            >
              {resetting ? "Resetting…" : "Reset Demo Data"}
            </button>
          </div>
          {resetMsg && <div className="text-[11px] text-emerald-700 font-medium">{resetMsg}</div>}
        </div>
      </div>
    </div>
  );
};
