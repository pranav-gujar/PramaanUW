import React, { useEffect, useState } from "react";
import { ArrowLeft, ArrowRight, CheckCircle2, Download, FileText, Loader2, ShieldAlert, ShieldCheck, Video, VideoOff } from "lucide-react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Legend } from "recharts";
import { API, downloadProtectedFile } from "../api/client";
import { ModeBadge, OutcomeBadge, StatusPill } from "../components/Badges";
import { FraudGraph } from "../components/FraudGraph";
import { collateralLabel, inr } from "../utils/format";
import { AuthUser } from "./AuthPage";

export const ApplicationDetailPage: React.FC<{
  appRef: string;
  user?: AuthUser;
  onOpenApp?: (ref: string) => void;
  onBack: () => void;
}> = ({
  appRef,
  user,
  onOpenApp,
  onBack,
}) => {
  const [app, setApp] = useState<any>(null);
  const [tab, setTab] = useState<"scorecard" | "policy" | "colending" | "forensics" | "connectors" | "kfs" | "consent">("scorecard");
  const [revName, setRevName] = useState(user?.full_name || "Credit Officer");
  const [revOutcome, setRevOutcome] = useState("APPROVE");
  const [revNotes, setRevNotes] = useState("");
  const [revVpd, setRevVpd] = useState(false);
  const [saving, setSaving] = useState(false);
  const [revMsg, setRevMsg] = useState("");
  const [simPathId, setSimPathId] = useState<string>("");
  const [simResult, setSimResult] = useState<any>(null);
  const [simLoading, setSimLoading] = useState(false);
  const [submittingRevised, setSubmittingRevised] = useState(false);
  const [simError, setSimError] = useState("");
  const [repayment, setRepayment] = useState<any>(null);
  const isStaff = !user || user.role === "officer" || user.role === "admin";

  useEffect(() => {
    setSimResult(null);
    setSimPathId("");
    setSimError("");
    setRepayment(null);
    API.getApp(appRef).then(setApp);
    API.repaymentAnalysis(appRef).then(setRepayment).catch(() => {});
  }, [appRef]);

  const handleSimulatePath = async (p: any) => {
    if (!p.patch) return;
    setSimError("");
    setSimPathId(p.id);
    setSimLoading(true);
    try {
      const res = await API.simulatePath(app.app_ref, p.patch);
      setSimResult({ ...res, title: p.title });
    } catch (e: any) {
      setSimError(e.message);
    } finally {
      setSimLoading(false);
    }
  };

  const handleSubmitRevised = async () => {
    if (!simResult?.revised_input) return;
    setSubmittingRevised(true);
    setSimError("");
    try {
      const created = await API.underwrite(simResult.revised_input);
      if (onOpenApp) onOpenApp(created.app_ref);
      else setApp(created);
    } catch (e: any) {
      setSimError(e.message);
    } finally {
      setSubmittingRevised(false);
    }
  };

  if (!app) return <div className="py-12 text-center text-sm text-slate-500">Loading credit assessment…</div>;

  const dp = app.decision_payload || {};
  const stages = dp.stages || [];
  const risk = dp.risk || {};
  const policy = dp.policy || {};
  const collateral = dp.collateral || {};
  const fraud = dp.fraud || {};
  const videoPd = dp.video_pd || {};
  const kfs = dp.kfs || {};
  const docs = app.documents || [];

  const submitReview = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!revNotes.trim()) return;
    setSaving(true);
    setRevMsg("");
    try {
      const updated = await API.reviewApp(app.app_ref, {
        reviewer_name: revName,
        new_outcome: revOutcome,
        notes: revNotes,
        video_pd_completed: revVpd,
      });
      setApp(updated);
      setRevNotes("");
      setRevMsg("Decision recorded in audit history.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3">
        <div className="flex items-start gap-3">
          <button onClick={onBack} className="mt-0.5 p-2 rounded-md border border-slate-300 bg-white hover:bg-slate-50 text-slate-600">
            <ArrowLeft className="w-4 h-4" />
          </button>
          <div>
            <div className="flex items-center gap-2.5 flex-wrap">
              <h1 className="text-xl font-semibold text-slate-900">{app.applicant_name}</h1>
              <OutcomeBadge outcome={app.outcome} size="md" />
            </div>
            <div className="text-xs text-slate-500 mt-0.5">
              {app.app_ref} · {app.product_type === "HL" ? "Home Loan" : "Loan Against Property"} ·{" "}
              {app.segment === "senp" ? "Self-Employed" : "Salaried"} · {app.city} · Processed in {app.total_latency_ms} ms
            </div>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2 shrink-0">
          {isStaff && (
            <button
              type="button"
              onClick={() => downloadProtectedFile(`/api/applications/${encodeURIComponent(app.app_ref)}/cam.pdf`, `${app.app_ref}_CAM.pdf`)}
              className="btn-secondary"
            >
              <FileText className="w-3.5 h-3.5" /> CAM (PDF)
            </button>
          )}
          <button
            type="button"
            onClick={() => downloadProtectedFile(`/api/applications/${encodeURIComponent(app.app_ref)}/kfs.pdf`, `${app.app_ref}_KFS.pdf`)}
            className="btn-secondary"
          >
            <Download className="w-3.5 h-3.5" /> Key Fact Statement (PDF)
          </button>
          {app.has_fpc_pdf && (
            <button
              type="button"
              onClick={() => downloadProtectedFile(`/api/applications/${encodeURIComponent(app.app_ref)}/fpc.pdf`, `${app.app_ref}_Decision_Notice.pdf`)}
              className="btn-primary"
            >
              <FileText className="w-3.5 h-3.5" /> Decision Notice (PDF)
            </button>
          )}
        </div>
      </div>

      {/* Assessment Summary Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
        <div className="card p-4">
          <div className="text-[11px] text-slate-500">Loan Amount</div>
          <div className="text-lg font-semibold text-slate-900 tabular-nums mt-0.5">{inr(app.loan_amount, true)}</div>
          <div className="text-[11px] text-slate-500">EMI {inr(app.proposed_emi)}/mo</div>
        </div>
        <div className="card p-4">
          <div className="text-[11px] text-slate-500">Credit Scorecard</div>
          <div className="text-lg font-semibold text-slate-900 tabular-nums mt-0.5">{app.scorecard_score} / 900</div>
          <div className="text-[11px] text-slate-500">Grade {app.risk_band} · {(app.pd_scorecard * 100).toFixed(2)}% PD</div>
        </div>
        <div className="card p-4">
          <div className="text-[11px] text-slate-500">Interest & APR</div>
          <div className="text-lg font-semibold text-emerald-700 tabular-nums mt-0.5">{app.apr_pct}% APR</div>
          <div className="text-[11px] text-slate-500">Nominal {app.interest_rate_pct}% p.a.</div>
        </div>
        <div className="card p-4">
          <div className="text-[11px] text-slate-500">LTV / FOIR</div>
          <div className="text-lg font-semibold text-slate-900 tabular-nums mt-0.5">
            {(app.effective_ltv * 100).toFixed(1)}% / {(app.effective_foir * 100).toFixed(1)}%
          </div>
          <div className="text-[11px] text-slate-500">
            Cap {(app.ltv_cap * 100).toFixed(0)}% / {(app.foir_cap * 100).toFixed(0)}%
            {app.dscr ? ` · DSCR ${app.dscr}x` : ""}
          </div>
        </div>
        <div className="card p-4">
          <div className="text-[11px] text-slate-500">Video Call (PD)</div>
          <div className="flex items-center gap-1.5 mt-1 text-sm font-semibold">
            {app.video_pd_required ? (
              <><Video className="w-4 h-4 text-amber-700" /><span className="text-amber-800">Required</span></>
            ) : (
              <><VideoOff className="w-4 h-4 text-emerald-700" /><span className="text-emerald-800">Not Needed</span></>
            )}
          </div>
          <div className="text-[10px] text-slate-500 mt-0.5 line-clamp-2">{videoPd.reason}</div>
        </div>
      </div>

      {/* Decision Summary */}
      <div className={`card p-4 border-l-4 ${app.outcome === "APPROVE" ? "border-l-emerald-600" : app.outcome === "REFER" ? "border-l-amber-500" : "border-l-red-600"}`}>
        <div className="text-xs font-semibold text-slate-900 mb-1.5">Reasons for Decision</div>
        <ul className="space-y-1 text-xs text-slate-700 list-disc pl-4">
          {(dp.reasons || []).map((r: string, i: number) => <li key={i}>{r}</li>)}
        </ul>
        {app.recommended_max_loan > 0 && app.recommended_max_loan < app.loan_amount && (
          <div className="mt-2 text-xs text-slate-700">
            Maximum eligible loan under current policy: <strong>{inr(app.recommended_max_loan)}</strong>
          </div>
        )}
      </div>

      {/* Interactive Counterfactual 'Path to Approval' Optimizer */}
      {(dp.paths_to_approval || []).length > 0 && (
        <div className="card p-5 space-y-4">
          <div>
            <div className="text-sm font-semibold text-slate-900">Path to Approval — Interactive Options</div>
            <p className="text-xs text-slate-500 mt-0.5">
              Select an option below to re-run the real underwriting engine live (without saving) and preview the exact new decision before submitting a revised application.
            </p>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
            {dp.paths_to_approval.map((p: any) => {
              const selected = simPathId === p.id;
              return (
                <div
                  key={p.id}
                  className={`p-3.5 rounded-md border text-xs flex flex-col justify-between gap-2.5 transition-colors ${
                    selected
                      ? "bg-emerald-50/70 border-emerald-500"
                      : p.feasible
                      ? "bg-emerald-50/30 border-emerald-200"
                      : "bg-red-50/40 border-red-200"
                  }`}
                >
                  <div className="space-y-1">
                    <div className={`font-semibold ${p.feasible ? "text-emerald-900" : "text-red-900"}`}>{p.title}</div>
                    <div className="text-[11px] font-medium text-slate-700">{p.action_label}</div>
                    <div className="text-[11px] text-slate-500 leading-snug">{p.impact}</div>
                  </div>
                  {p.feasible && p.patch && (
                    <button
                      type="button"
                      disabled={simLoading}
                      onClick={() => handleSimulatePath(p)}
                      className="w-full py-1.5 px-2.5 rounded border border-emerald-300 bg-white hover:bg-emerald-50 text-emerald-800 text-[11px] font-semibold transition-colors"
                    >
                      {simLoading && selected ? "Simulating…" : "Simulate This Option"}
                    </button>
                  )}
                </div>
              );
            })}
          </div>

          {simError && (
            <div className="p-2.5 rounded-md bg-red-50 border border-red-200 text-xs text-red-800">{simError}</div>
          )}

          {simResult && (
            <div className="border border-slate-200 rounded-md overflow-hidden bg-white">
              <div className="px-4 py-3 bg-slate-50 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2.5 flex-wrap text-xs">
                  <span className="font-semibold text-slate-900">Live Simulation: {simResult.title}</span>
                  <OutcomeBadge outcome={simResult.before.outcome} />
                  <ArrowRight className="w-3.5 h-3.5 text-slate-400" />
                  <OutcomeBadge outcome={simResult.after.outcome} />
                </div>
                <button
                  type="button"
                  disabled={submittingRevised}
                  onClick={handleSubmitRevised}
                  className="btn-primary py-1.5 px-3"
                >
                  {submittingRevised && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                  {submittingRevised ? "Submitting…" : "Submit Revised Application"}
                </button>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead className="bg-white text-slate-500 text-[11px] border-b border-slate-100">
                    <tr>
                      <th className="text-left px-4 py-2">Metric</th>
                      <th className="text-right px-4 py-2">Current Application</th>
                      <th className="text-right px-4 py-2">After Adjustment</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 tabular-nums">
                    <tr><td className="px-4 py-2 text-slate-600">Loan Amount</td><td className="px-4 py-2 text-right">{inr(simResult.before.loan_amount)}</td><td className="px-4 py-2 text-right font-semibold text-slate-900">{inr(simResult.after.loan_amount)}</td></tr>
                    <tr><td className="px-4 py-2 text-slate-600">Tenure</td><td className="px-4 py-2 text-right">{simResult.before.tenure_months} mo</td><td className="px-4 py-2 text-right font-semibold text-slate-900">{simResult.after.tenure_months} mo</td></tr>
                    <tr><td className="px-4 py-2 text-slate-600">Monthly Income</td><td className="px-4 py-2 text-right">{inr(simResult.before.declared_monthly_income)}</td><td className="px-4 py-2 text-right font-semibold text-slate-900">{inr(simResult.after.declared_monthly_income)}</td></tr>
                    <tr><td className="px-4 py-2 text-slate-600">Existing EMI</td><td className="px-4 py-2 text-right">{inr(simResult.before.existing_monthly_emi)}</td><td className="px-4 py-2 text-right font-semibold text-slate-900">{inr(simResult.after.existing_monthly_emi)}</td></tr>
                    <tr><td className="px-4 py-2 text-slate-600">Proposed Monthly EMI</td><td className="px-4 py-2 text-right">{inr(simResult.before.emi)}</td><td className="px-4 py-2 text-right font-semibold text-slate-900">{inr(simResult.after.emi)}</td></tr>
                    <tr><td className="px-4 py-2 text-slate-600">LTV / FOIR</td><td className="px-4 py-2 text-right">{simResult.before.ltv_pct}% / {simResult.before.foir_pct}%</td><td className="px-4 py-2 text-right font-semibold text-emerald-700">{simResult.after.ltv_pct}% / {simResult.after.foir_pct}%</td></tr>
                    <tr><td className="px-4 py-2 text-slate-600">Scorecard / Effective APR</td><td className="px-4 py-2 text-right">{simResult.before.scorecard_score} / {simResult.before.apr_pct}%</td><td className="px-4 py-2 text-right font-semibold text-emerald-700">{simResult.after.scorecard_score} / {simResult.after.apr_pct}%</td></tr>
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Loan Purpose Intelligence: PMAY, Balance Transfer, or Construction Tranches */}
      {(() => {
        const pi = dp.purpose_intel;
        if (!pi) return null;
        const pmay = pi.pmay;
        const bt = pi.balance_transfer;
        const tranches = pi.construction_tranches || [];
        const hasAny = (pmay && pmay.eligible) || bt || tranches.length > 0;
        if (!hasAny) return null;
        return (
          <div className="card p-5 space-y-4">
            <div className="text-sm font-semibold text-slate-900">
              Product-Specific Insights — {pi.loan_purpose.replace(/_/g, " ").replace(/\b\w/g, (c: string) => c.toUpperCase())}
            </div>

            {pmay && pmay.eligible && (
              <div className="p-3.5 rounded-md bg-emerald-50/50 border border-emerald-200 grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
                <div><div className="text-emerald-800">PMAY-U 2.0 Category</div><div className="font-semibold text-emerald-950 mt-0.5">{pmay.category} Eligible</div></div>
                <div><div className="text-emerald-800">Indicative Subsidy</div><div className="font-semibold text-emerald-950 tabular-nums mt-0.5">{inr(pmay.indicative_subsidy)}</div></div>
                <div><div className="text-emerald-800">Net Effective Loan</div><div className="font-semibold text-emerald-950 tabular-nums mt-0.5">{inr(pmay.net_effective_loan)}</div></div>
                <div><div className="text-emerald-800">Est. EMI Saving</div><div className="font-semibold text-emerald-950 tabular-nums mt-0.5">{inr(pmay.monthly_emi_saving)}/mo</div></div>
                <div className="col-span-2 md:col-span-4 text-[11px] text-emerald-900/80">{pmay.note}</div>
              </div>
            )}

            {bt && (
              <div className="p-3.5 rounded-md bg-sky-50/50 border border-sky-200 grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
                <div><div className="text-sky-900">Rate Comparison</div><div className="font-semibold text-slate-900 mt-0.5">{bt.old_rate_pct}% → {bt.new_rate_pct}%</div></div>
                <div><div className="text-sky-900">Monthly EMI Saving</div><div className="font-semibold text-emerald-800 tabular-nums mt-0.5">{inr(bt.monthly_saving)}/mo</div></div>
                <div><div className="text-sky-900">Net Lifetime Saving</div><div className="font-semibold text-emerald-800 tabular-nums mt-0.5">{inr(bt.net_lifetime_saving, true)}</div></div>
                <div><div className="text-sky-900">Fee Break-Even</div><div className="font-semibold text-slate-900 tabular-nums mt-0.5">{bt.breakeven_months ? `${bt.breakeven_months} months` : "N/A"}</div></div>
              </div>
            )}

            {tranches.length > 0 && (
              <div>
                <div className="text-xs font-medium text-slate-700 mb-2">Milestone-Based Construction Disbursal Schedule</div>
                <div className="grid grid-cols-1 md:grid-cols-4 gap-2.5 text-xs">
                  {tranches.map((tr: any) => (
                    <div key={tr.stage} className="p-3 rounded-md bg-slate-50 border border-slate-200 space-y-1">
                      <div className="font-semibold text-slate-900">{tr.stage}</div>
                      <div className="text-sm font-semibold text-[#B91C1C] tabular-nums">{tr.share_pct}% · {inr(tr.amount, true)}</div>
                      <div className="text-[10px] text-slate-500 leading-snug">{tr.verification_gate}</div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        );
      })()}

      {/* Processing Steps Overview */}
      <div className="card p-4">
        <div className="text-xs font-semibold text-slate-900 mb-3">Automated Check Steps</div>
        <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-8 gap-2">
          {stages.map((s: any) => (
            <div key={s.stage} className="p-2.5 rounded-md border border-slate-200 bg-slate-50/50 text-[10px] space-y-1">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-slate-700">Step {s.stage}</span>
                <span className={`w-2 h-2 rounded-full ${s.status === "PASS" ? "bg-emerald-600" : s.status === "WARN" ? "bg-amber-500" : "bg-red-600"}`} />
              </div>
              <div className="font-medium text-slate-900 leading-tight">{s.name}</div>
              <div className="text-slate-500 leading-snug line-clamp-2">{s.detail}</div>
            </div>
          ))}
        </div>
      </div>

      {/* Detail Tabs */}
      <div className="flex flex-wrap gap-1 border-b border-slate-200">
        {[
          { id: "scorecard", label: "Credit Score Breakdown" },
          { id: "policy", label: "Policy & Property Checks" },
          ...(isStaff ? [{ id: "colending", label: "Co-Lending (80:20)" }] : []),
          { id: "forensics", label: `Fraud & Statement Check (${(fraud.flags || []).length})` },
          { id: "connectors", label: "Data Sources Used" },
          { id: "kfs", label: "Key Fact Statement" },
          { id: "consent", label: "DPDP Consent Ledger" },
        ].map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id as any)}
            className={`px-4 py-2 text-xs font-medium border-b-2 transition-colors ${
              tab === t.id ? "border-[#B91C1C] text-[#B91C1C]" : "border-transparent text-slate-500 hover:text-slate-900"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === "scorecard" && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <div className="card p-5 lg:col-span-2">
            <h3 className="text-sm font-semibold text-slate-900 mb-1">Factors Affecting Credit Score</h3>
            <p className="text-xs text-slate-500 mb-4">Green bars raise the score; red bars lower the score.</p>
            <div className="space-y-2.5">
              {(risk.attributions || []).slice(0, 10).map((a: any) => {
                const w = Math.min(100, Math.abs(a.points_impact) * 1.6);
                const fav = a.points_impact >= 0;
                return (
                  <div key={a.feature} className="grid grid-cols-12 items-center gap-2 text-xs">
                    <div className="col-span-5 truncate">
                      <span className="font-medium text-slate-800">{a.label}</span>
                      <span className="text-[10px] text-slate-400 ml-1.5">({a.observed})</span>
                    </div>
                    <div className="col-span-5 bg-slate-100 h-2 rounded-full overflow-hidden">
                      <div className={`h-full rounded-full ${fav ? "bg-emerald-600" : "bg-red-600"}`} style={{ width: `${w}%` }} />
                    </div>
                    <div className={`col-span-2 text-right font-medium tabular-nums ${fav ? "text-emerald-700" : "text-red-700"}`}>
                      {fav ? "+" : ""}{a.points_impact} pts
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="card p-5 space-y-3 text-xs">
            <h3 className="text-sm font-semibold text-slate-900">Independent Model Cross-Check</h3>
            <p className="text-[11px] text-slate-500">A second model verifies the primary scorecard before automatic approval.</p>
            <div className="space-y-2 pt-1">
              <div className="flex justify-between py-1.5 border-b border-slate-100">
                <span className="text-slate-500">Primary Scorecard PD</span>
                <strong className="tabular-nums">{(app.pd_scorecard * 100).toFixed(2)}%</strong>
              </div>
              <div className="flex justify-between py-1.5 border-b border-slate-100">
                <span className="text-slate-500">Secondary Model PD</span>
                <strong className="tabular-nums">{(app.pd_challenger * 100).toFixed(2)}%</strong>
              </div>
              <div className="flex justify-between py-1.5 border-b border-slate-100">
                <span className="text-slate-500">Difference</span>
                <strong className="tabular-nums">{((risk.challenger_divergence || 0) * 100).toFixed(2)}%</strong>
              </div>
              <div className="flex justify-between items-center pt-1">
                <span className="text-slate-500">Status</span>
                <StatusPill status={risk.challenger_status || "CONVERGED"} />
              </div>
            </div>
            <div className="p-3 rounded-md bg-slate-50 border border-slate-200 text-[11px] text-slate-600">
              Personal attributes (gender, religion, caste) are never used in scoring.
            </div>
          </div>
        </div>
      )}

      {tab === "policy" && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <div className="card overflow-hidden lg:col-span-2">
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500 text-[11px] border-b border-slate-200">
                <tr>
                  <th className="text-left px-4 py-2.5">Rule</th>
                  <th className="text-left px-3 py-2.5">Check & Detail</th>
                  <th className="text-center px-3 py-2.5">Value</th>
                  <th className="text-center px-3 py-2.5">Limit</th>
                  <th className="text-right px-4 py-2.5">Result</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(policy.rules || []).map((r: any) => (
                  <tr key={r.rule_id}>
                    <td className="px-4 py-3 font-mono text-[10px] text-slate-500 whitespace-nowrap">{r.rule_id}</td>
                    <td className="px-3 py-3">
                      <div className="font-medium text-slate-900">{r.title}</div>
                      <div className="text-[11px] text-slate-500">{r.detail}</div>
                    </td>
                    <td className="px-3 py-3 text-center text-[11px] tabular-nums">{r.observed}</td>
                    <td className="px-3 py-3 text-center text-[11px] text-slate-500">{r.threshold}</td>
                    <td className="px-4 py-3 text-right"><StatusPill status={r.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="card p-5 space-y-3 text-xs">
            <h3 className="text-sm font-semibold text-slate-900">Property Valuation</h3>
            <div className="space-y-1.5">
              <div className="flex justify-between"><span className="text-slate-500">Title Class</span><strong>{collateralLabel(app.collateral_type)}</strong></div>
              <div className="flex justify-between"><span className="text-slate-500">Agreement Value</span><strong className="tabular-nums">{inr(collateral.agreement_value)}</strong></div>
              <div className="flex justify-between"><span className="text-slate-500">Stamp Duty</span><strong className="tabular-nums">{inr(collateral.stamp_duty_registration)}</strong></div>
              <div className="flex justify-between"><span className="text-slate-500">Estimated Market Value</span><strong className="tabular-nums">{inr(collateral.raw_avm_value)}</strong></div>
              <div className="flex justify-between"><span className="text-slate-500">Risk Haircut Applied</span><strong>{collateral.haircut_breakdown?.total_haircut_pct ?? 0}%</strong></div>
              <div className="flex justify-between pt-2 border-t border-slate-100"><span className="text-slate-500">Assessed Value</span><strong className="tabular-nums">{inr(collateral.assessed_value)}</strong></div>
              <div className="flex justify-between"><span className="text-slate-500">Valuation Method</span><strong className="text-slate-800">{collateral.collateral_route}</strong></div>
            </div>
            <div className={`p-2.5 rounded-md border text-[11px] ${app.stamp_duty_included_flag ? "bg-sky-50 border-sky-200 text-sky-900" : "bg-slate-50 border-slate-200 text-slate-600"}`}>
              {collateral.stamp_duty_rule_note}
            </div>
          </div>
        </div>
      )}

      {tab === "colending" && isStaff && (() => {
        const clm = dp.colending || { partners: [], eligible: false, headline: "Unavailable" };
        return (
          <div className="space-y-4">
            <div className={`card p-5 border-l-4 ${clm.eligible ? "border-l-emerald-600" : "border-l-slate-400"}`}>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="text-xs text-slate-500 font-medium">RBI Co-Lending Model (CLM) Routing Decision</div>
                  <div className="text-base font-semibold text-slate-900 mt-0.5">{clm.headline}</div>
                </div>
                <span className={`px-3 py-1 rounded border text-xs font-semibold ${clm.eligible ? "bg-emerald-50 text-emerald-800 border-emerald-200" : "bg-slate-100 text-slate-700 border-slate-200"}`}>
                  {clm.eligible ? "80:20 Split Ready" : clm.routing === "NOT_APPLICABLE" ? "Not Applicable" : "100% On-Book"}
                </span>
              </div>

              {clm.eligible && (
                <>
                  <div className="mt-4 h-3 w-full rounded-full overflow-hidden flex bg-slate-100">
                    <div className="bg-[#1e3a5f] h-full" style={{ width: "80%" }} title="Partner Bank 80%" />
                    <div className="bg-[#B91C1C] h-full" style={{ width: "20%" }} title="Hero Housing 20%" />
                  </div>
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mt-4 text-xs">
                    <div className="p-3 rounded-md bg-slate-50 border border-slate-200">
                      <div className="text-slate-500">Partner Bank Share (80%)</div>
                      <div className="font-semibold text-sm text-slate-900 tabular-nums mt-0.5">{inr(clm.bank_share_amount)}</div>
                    </div>
                    <div className="p-3 rounded-md bg-slate-50 border border-slate-200">
                      <div className="text-slate-500">HHFL Share (20%)</div>
                      <div className="font-semibold text-sm text-slate-900 tabular-nums mt-0.5">{inr(clm.hhfl_share_amount)}</div>
                    </div>
                    <div className="p-3 rounded-md bg-emerald-50 border border-emerald-200">
                      <div className="text-emerald-800">Blended Interest Rate</div>
                      <div className="font-semibold text-sm text-emerald-900 tabular-nums mt-0.5">{clm.blended_rate_pct}% <span className="text-[10px] font-normal">(vs {clm.hhfl_rate_pct}%)</span></div>
                    </div>
                    <div className="p-3 rounded-md bg-emerald-50 border border-emerald-200">
                      <div className="text-emerald-800">Borrower EMI Saving</div>
                      <div className="font-semibold text-sm text-emerald-900 tabular-nums mt-0.5">{inr(clm.monthly_emi_saving)}/mo</div>
                    </div>
                  </div>
                </>
              )}
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              {(clm.partners || []).map((pt: any) => (
                <div key={pt.id} className="card overflow-hidden">
                  <div className="px-4 py-3 border-b border-slate-200 flex items-center justify-between gap-2 bg-slate-50">
                    <div className="text-xs font-semibold text-slate-900">{pt.name}</div>
                    <span className={`px-2 py-0.5 rounded border text-[10px] font-semibold ${pt.eligible ? "bg-emerald-50 text-emerald-800 border-emerald-200" : "bg-red-50 text-red-800 border-red-200"}`}>
                      {pt.eligible ? "Eligible" : `${pt.failed_rules.length} Unmet`}
                    </span>
                  </div>
                  <table className="w-full text-[11px]">
                    <tbody className="divide-y divide-slate-100">
                      {pt.checks.map((c: any) => (
                        <tr key={c.rule}>
                          <td className="px-4 py-2 font-medium text-slate-700">{c.rule}</td>
                          <td className="px-2 py-2 text-right tabular-nums text-slate-800">{c.observed}</td>
                          <td className="px-2 py-2 text-right text-slate-400">{c.limit}</td>
                          <td className="px-4 py-2 text-right font-semibold">
                            <span className={c.passed ? "text-emerald-700" : "text-red-700"}>{c.passed ? "Pass" : "Fail"}</span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ))}
            </div>
            <div className="text-[11px] text-slate-500">
              Partner bank templates reflect standard RBI Co-Lending Model (80:20) reference criteria. Final partner credit policy parameters are configurable.
            </div>
          </div>
        );
      })()}

      {tab === "forensics" && (
        <div className="space-y-4">
          {app.fraud_graph && <FraudGraph graph={app.fraud_graph} />}
          <div className="card p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-900">Fraud, KYC & Document Integrity Report</h3>
              <span className={`text-xs font-semibold px-2.5 py-0.5 rounded border ${fraud.fraud_score >= 40 ? "bg-red-50 text-red-800 border-red-200" : "bg-emerald-50 text-emerald-800 border-emerald-200"}`}>
                Risk Score: {fraud.fraud_score} / 100
              </span>
            </div>
            {(fraud.flags || []).length === 0 ? (
              <div className="p-3 rounded-md bg-emerald-50 border border-emerald-200 text-xs text-emerald-900 flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4" /> No fraud, KYC, income mismatch, or duplicate property issues detected.
              </div>
            ) : (
              <div className="space-y-2">
                {fraud.flags.map((f: any, idx: number) => (
                  <div key={idx} className="p-3 rounded-md border border-red-200 bg-red-50 text-xs flex items-start gap-2.5">
                    <ShieldAlert className="w-4 h-4 text-red-700 shrink-0 mt-0.5" />
                    <div>
                      <div className="font-semibold text-red-900">{f.title}</div>
                      <div className="text-red-800 mt-0.5">{f.detail}</div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {docs.length > 0 && docs.map((d: any) => (
            <div key={d.id} className="card overflow-hidden">
              <div className="px-5 py-3.5 border-b border-slate-200 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="text-sm font-semibold text-slate-900">Bank Statement Transactions: {d.filename}</div>
                  <div className="text-[11px] text-slate-500">
                    PDF Producer: {d.forensics?.producer} · Balance errors found: <strong>{d.balance_mismatch_count}</strong>
                  </div>
                </div>
                {d.stealth_math_tamper_flag && (
                  <span className="px-2.5 py-1 rounded bg-red-50 border border-red-200 text-red-800 text-[11px] font-semibold">
                    Balance Math Tampered (Metadata Clean)
                  </span>
                )}
              </div>
              <div className="overflow-x-auto max-h-80 overflow-y-auto">
                <table className="w-full text-[11px]">
                  <thead className="bg-slate-50 text-slate-500 border-b border-slate-200 sticky top-0">
                    <tr>
                      <th className="text-left px-4 py-2">Date</th>
                      <th className="text-left px-3 py-2">Description</th>
                      <th className="text-center px-2 py-2">Type</th>
                      <th className="text-right px-3 py-2">Debit</th>
                      <th className="text-right px-3 py-2">Credit</th>
                      <th className="text-right px-3 py-2">Stated Balance</th>
                      <th className="text-right px-4 py-2">Math Check</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {d.transactions.map((t: any) => (
                      <tr key={t.row_index} className={t.is_math_mismatch ? "bg-red-50 text-red-900 font-medium" : ""}>
                        <td className="px-4 py-2 whitespace-nowrap">{t.txn_date}</td>
                        <td className="px-3 py-2">{t.description}</td>
                        <td className="px-2 py-2 text-center text-[10px] text-slate-500">{t.category}</td>
                        <td className="px-3 py-2 text-right tabular-nums">{t.debit ? inr(t.debit) : "—"}</td>
                        <td className="px-3 py-2 text-right tabular-nums">{t.credit ? inr(t.credit) : "—"}</td>
                        <td className="px-3 py-2 text-right tabular-nums">{inr(t.stated_balance)}</td>
                        <td className="px-4 py-2 text-right tabular-nums">
                          {t.is_math_mismatch ? (
                            <span className="text-red-700 font-semibold">Expected {inr(t.expected_balance)} (diff {inr(t.balance_delta)})</span>
                          ) : (
                            <span className="text-emerald-700">Valid</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ))}
        </div>
      )}

      {tab === "connectors" && (
        <div className="card overflow-hidden">
          <table className="w-full text-xs">
            <thead className="bg-slate-50 text-slate-500 text-[11px] border-b border-slate-200">
              <tr>
                <th className="text-left px-4 py-2.5">Data Source</th>
                <th className="text-left px-3 py-2.5">Integration Mode</th>
                <th className="text-center px-3 py-2.5">Status</th>
                <th className="text-right px-3 py-2.5">Time</th>
                <th className="text-left px-3 py-2.5">Summary</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(app.connector_logs || []).map((c: any, i: number) => (
                <tr key={i}>
                  <td className="px-4 py-3 font-medium text-slate-900">{c.connector_name}</td>
                  <td className="px-3 py-3"><ModeBadge mode={c.mode} /></td>
                  <td className="px-3 py-3 text-center"><StatusPill status={c.status} /></td>
                  <td className="px-3 py-3 text-right tabular-nums text-slate-600">{c.latency_ms} ms</td>
                  <td className="px-3 py-3 text-slate-600">{c.summary}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === "kfs" && (
        <div className="space-y-4">
        <div className="card p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">Key Fact Statement (KFS)</h3>
              <p className="text-xs text-slate-500">All-inclusive cost disclosure prepared per RBI circular.</p>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => downloadProtectedFile(`/api/applications/${encodeURIComponent(app.app_ref)}/amortization.csv`, `${app.app_ref}_Amortization.csv`)}
                className="btn-secondary"
              >
                <Download className="w-3.5 h-3.5" /> Full Schedule (CSV)
              </button>
              <button
                type="button"
                onClick={() => downloadProtectedFile(`/api/applications/${encodeURIComponent(app.app_ref)}/kfs.pdf`, `${app.app_ref}_KFS.pdf`)}
                className="btn-primary"
              >
                <Download className="w-3.5 h-3.5" /> Download KFS (PDF)
              </button>
            </div>
          </div>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
            <div className="p-3 rounded-md bg-slate-50 border border-slate-200"><div className="text-slate-500">Loan Amount</div><div className="font-semibold text-sm mt-0.5 tabular-nums">{inr(kfs.sanctioned_amount)}</div></div>
            <div className="p-3 rounded-md bg-slate-50 border border-slate-200"><div className="text-slate-500">Total Upfront Fees + GST</div><div className="font-semibold text-sm mt-0.5 tabular-nums">{inr(kfs.total_upfront_charges)}</div></div>
            <div className="p-3 rounded-md bg-slate-50 border border-slate-200"><div className="text-slate-500">Net Disbursal Amount</div><div className="font-semibold text-sm mt-0.5 tabular-nums">{inr(kfs.net_disbursed_amount)}</div></div>
            <div className="p-3 rounded-md bg-emerald-50 border border-emerald-200"><div className="text-emerald-800">Effective APR (IRR)</div><div className="font-semibold text-sm text-emerald-900 mt-0.5 tabular-nums">{kfs.effective_apr_pct}% p.a.</div></div>
          </div>
          <div className="text-[11px] text-slate-600">
            Cooling-off period: <strong>{kfs.cooling_off_days} days</strong> · Processing fee: <strong>{kfs.applied_fee_pct}%</strong> (+ 18% GST)
          </div>
        </div>

        {repayment && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="card p-5">
              <h3 className="text-sm font-semibold text-slate-900 mb-1">RBI Repo-Hike Stress Test (Floating Rate)</h3>
              <p className="text-xs text-slate-500 mb-3">Shows how benchmark interest rate increases affect EMI, FOIR limit, and total interest.</p>
              <table className="w-full text-xs">
                <thead className="bg-slate-50 text-slate-500 text-[11px] border-b border-slate-200">
                  <tr>
                    <th className="text-left px-3 py-2">Rate Scenario</th>
                    <th className="text-right px-2 py-2">New EMI</th>
                    <th className="text-right px-2 py-2">FOIR</th>
                    <th className="text-right px-2 py-2">Extra Interest</th>
                    <th className="text-right px-3 py-2">Buffer</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 tabular-nums">
                  {(repayment.stress_test || []).map((s: any) => (
                    <tr key={s.bps}>
                      <td className="px-3 py-2.5">
                        <div className="font-medium text-slate-900">{s.shock_label}</div>
                        <div className="text-[10px] text-slate-400">{s.rate_pct}% p.a.</div>
                      </td>
                      <td className="px-2 py-2.5 text-right font-medium">
                        {inr(s.emi)}
                        {s.emi_delta > 0 && <div className="text-[10px] text-slate-400">+{inr(s.emi_delta)}</div>}
                      </td>
                      <td className="px-2 py-2.5 text-right">{s.foir_pct}%</td>
                      <td className="px-2 py-2.5 text-right text-slate-600">{s.extra_interest > 0 ? `+${inr(s.extra_interest, true)}` : "—"}</td>
                      <td className="px-3 py-2.5 text-right">
                        <span className={`px-2 py-0.5 rounded border text-[10px] font-semibold ${s.status === "SAFE" ? "bg-emerald-50 text-emerald-800 border-emerald-200" : "bg-red-50 text-red-800 border-red-200"}`}>
                          {s.status === "SAFE" ? "Within Cap" : "FOIR Breach"}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="card p-5">
              <h3 className="text-sm font-semibold text-slate-900 mb-1">Year-by-Year Principal vs Interest</h3>
              <p className="text-xs text-slate-500 mb-3">Total repayment breakdown across {repayment.months_total} months ({(repayment.months_total / 12).toFixed(0)} years).</p>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={repayment.yearly_schedule}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
                    <XAxis dataKey="year" tick={{ fontSize: 10, fill: "#64748b" }} />
                    <YAxis
                      tick={{ fontSize: 10, fill: "#64748b" }}
                      tickFormatter={(v) => (v === 0 ? "₹0" : `₹${(v / 100000).toFixed(1)}L`)}
                    />
                    <Tooltip formatter={(val: any) => inr(Number(val))} contentStyle={{ borderRadius: 6, border: "1px solid #e2e8f0", fontSize: 12 }} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar dataKey="principal" stackId="a" fill="#1e3a5f" name="Principal" />
                    <Bar dataKey="interest" stackId="a" fill="#b91c1c" radius={[3, 3, 0, 0]} name="Interest" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        )}
        </div>
      )}

      {tab === "consent" && (
        <div className="card overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-200">
            <h3 className="text-sm font-semibold text-slate-900">DPDP Act 2023 Data Consent Record</h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Purpose-limited consent tracking with 5-year RBI retention disclosure and instant revoke capability.
            </p>
          </div>
          <table className="w-full text-xs">
            <thead className="bg-slate-50 text-slate-500 text-[11px] border-b border-slate-200">
              <tr>
                <th className="text-left px-5 py-2.5">Data Source</th>
                <th className="text-left px-3 py-2.5">Purpose</th>
                <th className="text-center px-3 py-2.5">Retention</th>
                <th className="text-center px-3 py-2.5">Status</th>
                <th className="text-right px-5 py-2.5">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(app.consents || []).map((cn: any) => (
                <tr key={cn.id}>
                  <td className="px-5 py-3 font-medium text-slate-900">{cn.data_source}</td>
                  <td className="px-3 py-3 text-slate-600">{cn.purpose}</td>
                  <td className="px-3 py-3 text-center text-slate-500">{Math.round(cn.retention_days / 365)} yrs</td>
                  <td className="px-3 py-3 text-center">
                    <span className={`px-2 py-0.5 rounded border text-[10px] font-semibold ${cn.status === "GRANTED" ? "bg-emerald-50 text-emerald-800 border-emerald-200" : "bg-red-50 text-red-800 border-red-200"}`}>
                      {cn.status === "GRANTED" ? "Active" : "Revoked"}
                    </span>
                  </td>
                  <td className="px-5 py-3 text-right">
                    {cn.status === "GRANTED" ? (
                      <button
                        type="button"
                        onClick={async () => {
                          const updated = await API.revokeConsent(app.app_ref, cn.id);
                          setApp(updated);
                        }}
                        className="text-xs font-medium text-red-700 hover:underline"
                      >
                        Revoke Consent
                      </button>
                    ) : (
                      <span className="text-[11px] text-slate-400">Logged</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Manual Credit Officer Review (Hidden from Borrowers) */}
      {isStaff && <div className="card p-5 space-y-3">
        <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
          <ShieldCheck className="w-4 h-4 text-slate-600" /> Credit Officer Review
        </div>
        <form onSubmit={submitReview} className="grid grid-cols-1 md:grid-cols-4 gap-3 text-xs">
          <input value={revName} onChange={(e) => setRevName(e.target.value)} placeholder="Officer name" className="rounded-md border border-slate-300 px-3 py-2" />
          <select value={revOutcome} onChange={(e) => setRevOutcome(e.target.value)} className="rounded-md border border-slate-300 px-3 py-2 bg-white">
            <option value="APPROVE">Approve</option>
            <option value="REFER">Keep Under Review</option>
            <option value="REJECT">Decline</option>
          </select>
          <input value={revNotes} onChange={(e) => setRevNotes(e.target.value)} placeholder="Add mandatory review remarks…" required className="md:col-span-2 rounded-md border border-slate-300 px-3 py-2" />
          <label className="flex items-center gap-2 text-slate-600 md:col-span-3">
            <input type="checkbox" checked={revVpd} onChange={(e) => setRevVpd(e.target.checked)} />
            Video Personal Discussion (PD) completed
          </label>
          <button type="submit" disabled={saving} className="btn-primary">{saving ? "Saving…" : "Save Decision"}</button>
        </form>
        {revMsg && <div className="text-xs text-emerald-700 font-medium">{revMsg}</div>}
        {(app.review_actions || []).length > 0 && (
          <div className="pt-2 border-t border-slate-100 space-y-1.5">
            {app.review_actions.map((r: any) => (
              <div key={r.id} className="text-[11px] bg-slate-50 rounded-md p-2.5 border border-slate-200">
                <strong>{r.reviewer_name}</strong> updated decision to <strong>{r.new_outcome}</strong>
                {r.video_pd_completed ? " (Video PD completed)" : ""}: “{r.notes}”
              </div>
            ))}
          </div>
        )}
      </div>}
    </div>
  );
};
