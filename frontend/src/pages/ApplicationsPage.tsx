import React, { useEffect, useState } from "react";
import { Download, Search, ShieldAlert } from "lucide-react";
import { API, downloadProtectedFile } from "../api/client";
import { OutcomeBadge } from "../components/Badges";
import { collateralLabel, inr } from "../utils/format";

export const ApplicationsPage: React.FC<{
  mode?: "all" | "refer";
  onOpenApp: (ref: string) => void;
}> = ({ mode = "all", onOpenApp }) => {
  const [rows, setRows] = useState<any[]>([]);
  const [outcome, setOutcome] = useState(mode === "refer" ? "REFER" : "ALL");
  const [product, setProduct] = useState("ALL");
  const [segment, setSegment] = useState("ALL");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setOutcome(mode === "refer" ? "REFER" : "ALL");
  }, [mode]);

  useEffect(() => {
    setLoading(true);
    API.listApps({ outcome, product_type: product, segment, search })
      .then(setRows)
      .finally(() => setLoading(false));
  }, [outcome, product, segment, search]);

  return (
    <div className="space-y-5">
      <div className="flex flex-col md:flex-row md:items-end md:justify-between gap-2">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 tracking-tight">
            {mode === "refer" ? "Manual Review Queue" : "All Applications"}
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            {mode === "refer"
              ? "Applications that need a credit officer's review due to borderline ratios, non-standard property titles, or missing bureau data."
              : "Complete record of all submitted Home Loan and Loan Against Property applications."}
          </p>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-xs text-slate-500 tabular-nums">{rows.length} applications</span>
          <button
            type="button"
            onClick={() => downloadProtectedFile("/api/applications/export.csv", "PramaanUW_Applications.csv")}
            className="btn-secondary py-1.5 px-3"
          >
            <Download className="w-3.5 h-3.5" /> Export CSV
          </button>
        </div>
      </div>

      {/* Filters */}
      <div className="card p-3 flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            placeholder="Search by applicant name, reference ID, city, or property ID…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-8 pr-3 py-1.5 rounded-md border border-slate-300 text-xs focus:outline-none focus:border-red-700"
          />
        </div>
        {mode !== "refer" && (
          <select value={outcome} onChange={(e) => setOutcome(e.target.value)} className="rounded-md border border-slate-300 px-2.5 py-1.5 text-xs bg-white">
            <option value="ALL">All Decisions</option>
            <option value="APPROVE">Approved</option>
            <option value="REFER">Under Review</option>
            <option value="REJECT">Declined</option>
          </select>
        )}
        <select value={product} onChange={(e) => setProduct(e.target.value)} className="rounded-md border border-slate-300 px-2.5 py-1.5 text-xs bg-white">
          <option value="ALL">All Loan Types</option>
          <option value="HL">Home Loan</option>
          <option value="LAP">Loan Against Property</option>
        </select>
        <select value={segment} onChange={(e) => setSegment(e.target.value)} className="rounded-md border border-slate-300 px-2.5 py-1.5 text-xs bg-white">
          <option value="ALL">All Borrowers</option>
          <option value="salaried">Salaried</option>
          <option value="senp">Self-Employed</option>
        </select>
      </div>

      {/* Table */}
      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="bg-slate-50 text-slate-500 text-[11px] font-medium border-b border-slate-200">
              <tr>
                <th className="text-left px-5 py-2.5">Applicant</th>
                <th className="text-left px-3 py-2.5">Loan Type</th>
                <th className="text-right px-3 py-2.5">Amount</th>
                <th className="text-left px-3 py-2.5">Property Title</th>
                <th className="text-center px-3 py-2.5">Score / Risk</th>
                <th className="text-center px-3 py-2.5">LTV / FOIR</th>
                <th className="text-center px-3 py-2.5">Video Call</th>
                <th className="text-right px-5 py-2.5">Decision</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr><td colSpan={8} className="text-center py-10 text-slate-400">Loading applications…</td></tr>
              ) : rows.length === 0 ? (
                <tr><td colSpan={8} className="text-center py-10 text-slate-400">No matching applications found.</td></tr>
              ) : (
                rows.map((a) => (
                  <tr key={a.app_ref} onClick={() => onOpenApp(a.app_ref)} className="hover:bg-slate-50 cursor-pointer transition-colors">
                    <td className="px-5 py-3">
                      <div className="flex items-center gap-2">
                        <span className="font-medium text-slate-900">{a.applicant_name}</span>
                        {!a.is_seeded && (
                          <span className="px-1.5 py-0.5 rounded bg-red-50 text-red-700 border border-red-200 text-[9px] font-semibold">
                            New
                          </span>
                        )}
                      </div>
                      <div className="text-[11px] text-slate-400">{a.app_ref} · {a.city}</div>
                    </td>
                    <td className="px-3 py-3 text-slate-600">
                      {a.product_type === "HL" ? "Home Loan" : "LAP"} · {a.segment === "senp" ? "Self-Employed" : "Salaried"}
                    </td>
                    <td className="px-3 py-3 text-right font-medium text-slate-900 tabular-nums">{inr(a.loan_amount, true)}</td>
                    <td className="px-3 py-3 text-slate-600">{collateralLabel(a.collateral_type)}</td>
                    <td className="px-3 py-3 text-center tabular-nums">
                      <div className="font-semibold text-slate-900">{a.scorecard_score}</div>
                      <div className="text-[10px] text-slate-400">{(a.pd_scorecard * 100).toFixed(2)}% PD · Grade {a.risk_band}</div>
                    </td>
                    <td className="px-3 py-3 text-center tabular-nums text-slate-600">
                      {(a.effective_ltv * 100).toFixed(1)}% / {(a.effective_foir * 100).toFixed(1)}%
                    </td>
                    <td className="px-3 py-3 text-center text-[11px]">
                      {a.video_pd_required ? (
                        <span className="text-amber-800 font-medium">Required</span>
                      ) : (
                        <span className="text-slate-400">Not needed</span>
                      )}
                    </td>
                    <td className="px-5 py-3 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        {a.tamper_detected && <ShieldAlert className="w-3.5 h-3.5 text-red-700" />}
                        <OutcomeBadge outcome={a.outcome} />
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
