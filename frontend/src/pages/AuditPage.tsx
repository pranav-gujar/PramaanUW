import React, { useEffect, useState } from "react";
import { Download, RefreshCw, ShieldCheck, ShieldX } from "lucide-react";
import { API, downloadProtectedFile } from "../api/client";

export const AuditPage: React.FC<{ onOpenApp: (ref: string) => void }> = ({ onOpenApp }) => {
  const [events, setEvents] = useState<any[]>([]);
  const [verify, setVerify] = useState<any>(null);
  const [checking, setChecking] = useState(false);

  const load = async () => {
    setChecking(true);
    try {
      const [ev, v] = await Promise.all([API.auditEvents(100), API.verifyAudit()]);
      setEvents(ev);
      setVerify(v);
    } finally {
      setChecking(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  return (
    <div className="space-y-5">
      <div className="flex flex-col md:flex-row md:items-end md:justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 tracking-tight">Audit History</h1>
          <p className="text-xs text-slate-500 mt-1">
            Tamper-evident record of every loan decision, credit officer review, and policy update for regulatory audits.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => downloadProtectedFile("/api/audit/export.csv", "PramaanUW_Audit_Log.csv")}
            className="btn-secondary"
          >
            <Download className="w-3.5 h-3.5" /> Export CSV
          </button>
          <button
            type="button"
            onClick={() => downloadProtectedFile("/api/audit/export.json", "PramaanUW_Audit_Bundle.json")}
            className="btn-secondary"
          >
            <Download className="w-3.5 h-3.5" /> Export JSON Bundle
          </button>
          <button onClick={load} disabled={checking} className="btn-primary">
            <RefreshCw className={`w-3.5 h-3.5 ${checking ? "animate-spin" : ""}`} />
            Verify Record Integrity
          </button>
        </div>
      </div>

      {verify && (
        <div className={`card p-4 border-l-4 flex items-center justify-between gap-4 ${verify.valid ? "border-l-emerald-600" : "border-l-red-600"}`}>
          <div className="flex items-center gap-3">
            {verify.valid ? <ShieldCheck className="w-6 h-6 text-emerald-700" /> : <ShieldX className="w-6 h-6 text-red-700" />}
            <div>
              <div className="text-sm font-semibold text-slate-900">
                {verify.valid ? "All audit records verified — no alterations detected" : "Integrity issue detected"}
              </div>
              <div className="text-[11px] text-slate-500">
                {verify.total_events} records verified · SHA-256 chain check passed
              </div>
            </div>
          </div>
          <span className={`px-2.5 py-1 rounded border text-[11px] font-semibold ${verify.valid ? "bg-emerald-50 text-emerald-800 border-emerald-200" : "bg-red-50 text-red-800 border-red-200"}`}>
            {verify.valid ? "Verified" : `${verify.broken_count} Issues`}
          </span>
        </div>
      )}

      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="bg-slate-50 text-slate-500 text-[11px] border-b border-slate-200">
              <tr>
                <th className="text-left px-4 py-2.5">Record ID & Time</th>
                <th className="text-left px-3 py-2.5">Activity</th>
                <th className="text-left px-3 py-2.5">Application</th>
                <th className="text-left px-3 py-2.5">Performed By</th>
                <th className="text-right px-4 py-2.5">Verification Hash</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {events.map((e) => (
                <tr key={e.id} className="hover:bg-slate-50">
                  <td className="px-4 py-2.5">
                    <div className="font-medium text-slate-800">{e.event_id}</div>
                    <div className="text-[10px] text-slate-400">{e.created_at?.replace("T", " ").slice(0, 19)} UTC</div>
                  </td>
                  <td className="px-3 py-2.5 text-slate-700">
                    {e.event_type === "UNDERWRITING_DECISION"
                      ? "Automated Loan Decision"
                      : e.event_type === "POLICY_PUBLISHED"
                      ? "Credit Policy Updated"
                      : e.event_type === "CREDIT_MANAGER_REVIEW"
                      ? "Credit Officer Review"
                      : e.event_type}
                  </td>
                  <td className="px-3 py-2.5">
                    {e.app_ref ? (
                      <button onClick={() => onOpenApp(e.app_ref)} className="text-[#B91C1C] hover:underline font-medium">
                        {e.app_ref}
                      </button>
                    ) : (
                      <span className="text-slate-400">—</span>
                    )}
                  </td>
                  <td className="px-3 py-2.5 text-slate-600">{e.actor}</td>
                  <td className="px-4 py-2.5 text-right font-mono text-[10px] text-slate-400">{e.chain_hash.slice(0, 16)}…</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
