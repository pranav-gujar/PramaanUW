import React, { useEffect, useState } from "react";
import { RotateCcw } from "lucide-react";
import { API } from "../api/client";
import { OutcomeBadge } from "../components/Badges";
import { inr } from "../utils/format";
import { AuthUser } from "./AuthPage";

export const PolicyStudioPage: React.FC<{
  user?: AuthUser;
  onPublished: () => void;
  onOpenApp: (ref: string) => void;
}> = ({ user, onPublished, onOpenApp }) => {
  const [policies, setPolicies] = useState<any[]>([]);
  const [proposals, setProposals] = useState<any[]>([]);
  const [draft, setDraft] = useState<any>(null);
  const [sim, setSim] = useState<any>(null);
  const [running, setRunning] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [pubName, setPubName] = useState("Updated Lending Policy");
  const [msg, setMsg] = useState("");
  const isAdmin = !user || user.role === "admin";

  const load = async () => {
    const [list, props] = await Promise.all([API.listPolicies(), API.listProposals()]);
    setPolicies(list);
    setProposals(props);
    const active = list.find((p: any) => p.is_active) || list[0];
    if (active) setDraft({ ...active.config });
  };

  useEffect(() => {
    load();
  }, []);

  if (!draft) return <div className="py-12 text-center text-sm text-slate-500">Loading credit policy…</div>;

  const active = policies.find((p) => p.is_active);
  const setNum = (k: string, v: number) => setDraft((prev: any) => ({ ...prev, [k]: v }));

  const runSim = async () => {
    setRunning(true);
    setMsg("");
    try {
      setSim(await API.simulatePolicy(draft));
    } finally {
      setRunning(false);
    }
  };

  const handlePrimaryAction = async () => {
    setSubmitting(true);
    setMsg("");
    try {
      if (isAdmin) {
        await API.publishPolicy({
          name: pubName,
          description: "Applied directly by Risk Head after impact preview.",
          created_by: user?.full_name || "Risk Head",
          config: draft,
        });
        setMsg("New policy saved and applied to future applications.");
      } else {
        await API.createProposal({
          name: pubName,
          description: "Submitted by Credit Officer via Maker-Checker workflow.",
          created_by: user?.full_name || "Credit Officer",
          config: draft,
        });
        setMsg("Proposal submitted! Waiting for Risk Head approval.");
      }
      await load();
      onPublished();
    } catch (e: any) {
      setMsg(e.message);
    } finally {
      setSubmitting(false);
    }
  };

  const decideProp = async (ref: string, decision: "APPROVE" | "REJECT") => {
    await API.decideProposal(ref, decision, decision === "APPROVE" ? "Approved after impact check" : "Rejected during governance review");
    await load();
    onPublished();
  };

  const deltaText = (d: number, invertGood = false) => {
    if (d === 0) return <span className="text-slate-400 text-[11px]">No change</span>;
    const good = invertGood ? d <= 0 : d >= 0;
    return <span className={`text-[11px] font-semibold ${good ? "text-emerald-700" : "text-red-700"}`}>{d > 0 ? `+${d}` : d}</span>;
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold text-slate-900 tracking-tight">Credit Policy & Rules</h1>
        <p className="text-xs text-slate-500 mt-1">
          Preview how rule changes affect existing applications. Protected by <strong>Maker-Checker governance</strong>: Credit Officers propose changes, and the Risk Head approves them live.
        </p>
      </div>

      {/* Maker-Checker Pending Queue */}
      {proposals.filter((p) => p.status === "PENDING").length > 0 && (
        <div className="card p-5 space-y-3 border-l-4 border-l-amber-500">
          <div className="text-sm font-semibold text-slate-900">Pending Policy Approvals (Maker-Checker)</div>
          <div className="space-y-2">
            {proposals.filter((p) => p.status === "PENDING").map((pr) => (
              <div key={pr.proposal_ref} className="flex flex-col md:flex-row md:items-center md:justify-between gap-3 p-3 rounded-md bg-slate-50 border border-slate-200 text-xs">
                <div>
                  <div className="font-semibold text-slate-900">{pr.name}</div>
                  <div className="text-[11px] text-slate-500 mt-0.5">
                    Proposed by <strong>{pr.proposed_by}</strong> · {pr.description}
                  </div>
                </div>
                {isAdmin ? (
                  <div className="flex items-center gap-2 shrink-0">
                    <button onClick={() => decideProp(pr.proposal_ref, "APPROVE")} className="btn-primary py-1.5 px-3">
                      Approve & Activate
                    </button>
                    <button onClick={() => decideProp(pr.proposal_ref, "REJECT")} className="btn-secondary py-1.5 px-3">
                      Reject
                    </button>
                  </div>
                ) : (
                  <span className="px-2 py-0.5 rounded bg-amber-50 text-amber-800 border border-amber-200 text-[10px] font-semibold">
                    Awaiting Risk Head
                  </span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="card p-5 space-y-4">
          <div className="flex items-center justify-between pb-2 border-b border-slate-100">
            <h2 className="text-sm font-semibold text-slate-900">Lending Parameters</h2>
            <button
              onClick={() => {
                if (active) setDraft({ ...active.config });
                setSim(null);
              }}
              className="text-[11px] text-slate-500 hover:text-slate-900 flex items-center gap-1"
            >
              <RotateCcw className="w-3 h-3" /> Reset
            </button>
          </div>

          <div className="space-y-3.5 text-xs">
            {[
              { key: "hl_ltv_up_to_30l", label: "Home Loan LTV Limit (≤ ₹30L)", min: 0.7, max: 0.9, step: 0.01, fmt: (v: number) => `${(v * 100).toFixed(0)}%` },
              { key: "lap_ltv_residential", label: "LAP LTV Limit (Residential)", min: 0.45, max: 0.7, step: 0.01, fmt: (v: number) => `${(v * 100).toFixed(0)}%` },
              { key: "lap_foir_cap", label: "LAP Max FOIR Limit", min: 0.4, max: 0.65, step: 0.01, fmt: (v: number) => `${(v * 100).toFixed(0)}%` },
              { key: "senp_dscr_target", label: "Self-Employed Min DSCR", min: 1.05, max: 1.6, step: 0.05, fmt: (v: number) => `${v.toFixed(2)}x` },
              { key: "min_cibil_auto_approve", label: "Minimum CIBIL for Auto-Approval", min: 640, max: 760, step: 5, fmt: (v: number) => `${v}` },
              { key: "pd_approve_cutoff", label: "Max Risk (PD) for Auto-Approval", min: 0.02, max: 0.1, step: 0.005, fmt: (v: number) => `${(v * 100).toFixed(1)}%` },
              { key: "video_pd_score_threshold", label: "Score Requiring Video Call (PD)", min: 680, max: 820, step: 5, fmt: (v: number) => `${v}` },
            ].map((s) => (
              <div key={s.key}>
                <div className="flex justify-between mb-1">
                  <span className="text-slate-700 font-medium">{s.label}</span>
                  <span className="font-semibold text-slate-900 tabular-nums">{s.fmt(Number(draft[s.key]))}</span>
                </div>
                <input
                  type="range"
                  min={s.min}
                  max={s.max}
                  step={s.step}
                  value={Number(draft[s.key])}
                  onChange={(e) => setNum(s.key, Number(e.target.value))}
                  className="w-full accent-[#B91C1C]"
                />
              </div>
            ))}
          </div>

          <button onClick={runSim} disabled={running} className="btn-secondary w-full py-2.5">
            {running ? "Calculating Impact…" : "Preview Impact on Existing Loans"}
          </button>

          <div className="pt-3 border-t border-slate-100 space-y-2">
            <input value={pubName} onChange={(e) => setPubName(e.target.value)} className="field-input mt-0" placeholder="Policy name" />
            <button onClick={handlePrimaryAction} disabled={submitting} className="btn-primary w-full py-2.5">
              {submitting ? "Processing…" : isAdmin ? "Apply Policy Live" : "Submit Proposal for Approval"}
            </button>
            {msg && <div className="text-[11px] text-emerald-700 font-medium">{msg}</div>}
          </div>
        </div>

        <div className="lg:col-span-2 space-y-4">
          {!sim ? (
            <div className="card p-10 text-center text-slate-500 text-xs space-y-1.5">
              <div className="font-semibold text-slate-800 text-sm">No impact preview generated yet</div>
              <p>Move any slider on the left and click <strong>Preview Impact on Existing Loans</strong> to see how approvals, manual reviews, and portfolio risk would change.</p>
            </div>
          ) : (
            <>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                <div className="card p-4">
                  <div className="text-[11px] text-slate-500">Approval Rate</div>
                  <div className="text-xl font-semibold tabular-nums mt-0.5">{sim.candidate.approve_pct}%</div>
                  <div className="mt-0.5">{deltaText(sim.delta.approve_pct)} <span className="text-[10px] text-slate-400">vs {sim.baseline.approve_pct}%</span></div>
                </div>
                <div className="card p-4">
                  <div className="text-[11px] text-slate-500">Automated Rate</div>
                  <div className="text-xl font-semibold tabular-nums mt-0.5">{sim.candidate.stp_pct}%</div>
                  <div className="mt-0.5">{deltaText(sim.delta.stp_pct)} <span className="text-[10px] text-slate-400">vs {sim.baseline.stp_pct}%</span></div>
                </div>
                <div className="card p-4">
                  <div className="text-[11px] text-slate-500">Video Call Rate</div>
                  <div className="text-xl font-semibold tabular-nums mt-0.5">{sim.candidate.video_pd_pct}%</div>
                  <div className="mt-0.5">{deltaText(sim.delta.video_pd_pct, true)} <span className="text-[10px] text-slate-400">vs {sim.baseline.video_pd_pct}%</span></div>
                </div>
                <div className="card p-4">
                  <div className="text-[11px] text-slate-500">Avg Approved PD</div>
                  <div className="text-xl font-semibold tabular-nums mt-0.5">{sim.candidate.avg_approved_pd_pct}%</div>
                  <div className="mt-0.5">{deltaText(sim.delta.avg_approved_pd_pct, true)} <span className="text-[10px] text-slate-400">vs {sim.baseline.avg_approved_pd_pct}%</span></div>
                </div>
              </div>

              <div className="card overflow-hidden">
                <div className="px-5 py-3.5 border-b border-slate-200 text-sm font-semibold text-slate-900">
                  Affected Applications ({sim.flipped_count} of {sim.total_apps})
                </div>
                {sim.flipped_cases.length === 0 ? (
                  <div className="p-6 text-center text-xs text-slate-400">No applications changed decision under these settings.</div>
                ) : (
                  <div className="overflow-x-auto max-h-80 overflow-y-auto">
                    <table className="w-full text-xs">
                      <thead className="bg-slate-50 text-slate-500 text-[11px] border-b border-slate-200">
                        <tr>
                          <th className="text-left px-4 py-2">Applicant</th>
                          <th className="text-left px-3 py-2">Loan Type</th>
                          <th className="text-right px-3 py-2">Amount</th>
                          <th className="text-center px-3 py-2">LTV / FOIR</th>
                          <th className="text-right px-4 py-2">Change</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {sim.flipped_cases.map((f: any) => (
                          <tr key={f.app_ref} onClick={() => onOpenApp(f.app_ref)} className="hover:bg-slate-50 cursor-pointer">
                            <td className="px-4 py-2.5">
                              <div className="font-medium text-slate-900">{f.applicant_name}</div>
                              <div className="text-[10px] text-slate-400">{f.app_ref}</div>
                            </td>
                            <td className="px-3 py-2.5 text-slate-600">{f.product_type === "HL" ? "Home Loan" : "LAP"}</td>
                            <td className="px-3 py-2.5 text-right tabular-nums">{inr(f.loan_amount, true)}</td>
                            <td className="px-3 py-2.5 text-center tabular-nums text-slate-600">{f.ltv_pct}% / {f.foir_pct}%</td>
                            <td className="px-4 py-2.5 text-right">
                              <div className="inline-flex items-center gap-1.5">
                                <OutcomeBadge outcome={f.from_outcome} />
                                <span className="text-slate-400">→</span>
                                <OutcomeBadge outcome={f.to_outcome} />
                              </div>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </>
          )}

          <div className="card p-5">
            <div className="text-xs font-semibold text-slate-900 mb-2.5">Policy Change History</div>
            <div className="space-y-1.5">
              {policies.map((p) => (
                <div key={p.id} className="flex items-center justify-between text-xs py-2 px-3 rounded-md bg-slate-50 border border-slate-200">
                  <div>
                    <span className="font-medium text-slate-900">{p.name}</span>
                    <span className="text-slate-400 ml-2 text-[11px]">
                      Proposed: {p.created_by} · Approved: {p.approved_by || "Risk Head"}
                    </span>
                  </div>
                  <span className={`text-[10px] font-semibold px-2 py-0.5 rounded border ${p.is_active ? "bg-emerald-50 text-emerald-800 border-emerald-200" : "bg-white text-slate-500 border-slate-200"}`}>
                    {p.is_active ? "Active" : "Previous"}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
