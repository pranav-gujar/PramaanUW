import React, { useEffect, useState } from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  CartesianGrid,
} from "recharts";
import { ArrowRight, ShieldAlert } from "lucide-react";
import { API } from "../api/client";
import { KpiCard, OutcomeBadge } from "../components/Badges";
import { RouteKey } from "../components/Layout";
import { collateralLabel, inr, pct } from "../utils/format";

const COL_COLORS = ["#1e3a5f", "#475569", "#0284c7", "#b45309", "#b91c1c"];

export const OverviewPage: React.FC<{
  onNavigate: (r: RouteKey) => void;
  onOpenApp: (ref: string) => void;
}> = ({ onNavigate, onOpenApp }) => {
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    API.overview().then(setData).catch((e) => setError(e.message));
  }, []);

  if (error) {
    return (
      <div className="card p-6 text-red-700 text-sm">
        Unable to connect to the server ({error}). Please start the application and refresh.
      </div>
    );
  }
  if (!data) {
    return <div className="text-sm text-slate-500 py-12 text-center">Loading dashboard…</div>;
  }

  const { kpis, hhfl_benchmarks: b } = data;
  const colData = (data.collateral_mix || []).map((c: any) => ({
    name: collateralLabel(c.type),
    value: c.count,
  }));

  return (
    <div className="space-y-6">
      {/* Clean Official Page Header (no dark banner) */}
      <div className="flex flex-col md:flex-row md:items-end md:justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 tracking-tight">Dashboard</h1>
          <p className="text-xs text-slate-500 mt-1">
            Portfolio summary for automated Home Loan and Loan Against Property underwriting.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button onClick={() => onNavigate("policy")} className="btn-secondary">
            Review Credit Policy
          </button>
          <button onClick={() => onNavigate("refer")} className="btn-secondary">
            Manual Review Queue ({kpis.refer_count})
          </button>
        </div>
      </div>

      {/* Reference Portfolio Summary Strip (Pure White) */}
      <div className="card px-5 py-3.5 grid grid-cols-2 md:grid-cols-5 gap-4 text-xs">
        <div>
          <div className="text-[11px] text-slate-500">Portfolio AUM</div>
          <div className="font-semibold text-slate-900 mt-0.5 tabular-nums">₹{b.aum_crore.toLocaleString("en-IN")} Cr</div>
        </div>
        <div>
          <div className="text-[11px] text-slate-500">Average Ticket Size</div>
          <div className="font-semibold text-slate-900 mt-0.5 tabular-nums">₹{b.avg_ticket_lakh} Lakh</div>
        </div>
        <div>
          <div className="text-[11px] text-slate-500">Borrower Profile</div>
          <div className="font-semibold text-slate-900 mt-0.5">{b.senp_share_pct}% Self-Employed · {b.salaried_share_pct}% Salaried</div>
        </div>
        <div>
          <div className="text-[11px] text-slate-500">Current GNPA</div>
          <div className="font-semibold text-slate-900 mt-0.5 tabular-nums">{b.gnpa_fy26_pct}% (prior: {b.gnpa_fy25_pct}%)</div>
        </div>
        <div>
          <div className="text-[11px] text-slate-500">Credit Rating</div>
          <div className="font-semibold text-slate-900 mt-0.5">{b.credit_rating}</div>
        </div>
      </div>

      {/* Key KPIs */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard
          label="Automated Decisions (STP)"
          value={pct(kpis.stp_pct)}
          sub={`${kpis.approve_count} approved · ${kpis.reject_count} declined without manual review`}
          tone="emerald"
        />
        <KpiCard
          label="Pending Manual Review"
          value={`${kpis.refer_count}`}
          sub={`${pct(kpis.refer_pct)} of ${kpis.total_applications} applications flagged for credit officer`}
          tone="amber"
        />
        <KpiCard
          label="Video Call Checks Avoided"
          value={pct(kpis.video_pd_saved_pct)}
          sub="Verified digitally with no Video PD call required"
        />
        <KpiCard
          label="Co-Lending Capital Freed"
          value={inr(kpis.colending_capital_freed_inr, true)}
          sub={`${kpis.colending_eligible_count} loans qualify for 80:20 partner bank split`}
        />
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="card p-5 lg:col-span-2">
          <div className="mb-4">
            <h2 className="text-sm font-semibold text-slate-900">Applications by Risk Grade</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Grade A (lowest risk) to Grade E (highest risk) across {kpis.total_applications} loan applications.
            </p>
          </div>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.risk_band_mix}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
                <XAxis dataKey="band" tick={{ fontSize: 12, fill: "#475569" }} axisLine={{ stroke: "#e2e8f0" }} tickLine={false} />
                <YAxis tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={{ borderRadius: 6, border: "1px solid #e2e8f0", fontSize: 12 }} />
                <Bar dataKey="count" radius={[4, 4, 0, 0]} name="Applications" maxBarSize={64}>
                  {data.risk_band_mix.map((entry: any) => {
                    const fill =
                      entry.band === "A"
                        ? "#15803d"
                        : entry.band === "B"
                        ? "#0369a1"
                        : entry.band === "C"
                        ? "#b45309"
                        : entry.band === "D"
                        ? "#c2410c"
                        : "#b91c1c";
                    return <Cell key={entry.band} fill={fill} />;
                  })}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-5">
          <h2 className="text-sm font-semibold text-slate-900">Property Title Breakdown</h2>
          <p className="text-xs text-slate-500 mt-0.5 mb-3">Distribution of collateral types in portfolio</p>
          <div className="h-44">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={colData} dataKey="value" nameKey="name" innerRadius={44} outerRadius={68} paddingAngle={2}>
                  {colData.map((_: any, i: number) => (
                    <Cell key={i} fill={COL_COLORS[i % COL_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip contentStyle={{ borderRadius: 6, border: "1px solid #e2e8f0", fontSize: 12 }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="grid grid-cols-2 gap-x-3 gap-y-1.5 mt-2 text-[11px]">
            {colData.map((c: any, i: number) => (
              <div key={c.name} className="flex items-center justify-between text-slate-600">
                <span className="flex items-center gap-1.5 truncate">
                  <span className="w-2 h-2 rounded-full shrink-0" style={{ background: COL_COLORS[i % COL_COLORS.length] }} />
                  {c.name}
                </span>
                <span className="font-semibold text-slate-900 tabular-nums">{c.value}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Branch / City Risk & Fraud Early-Warning Monitor */}
      {(data.branch_monitor || []).length > 0 && (
        <div className="card overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Branch & City Risk Early-Warning Monitor</h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Live micro-market concentration across cities to help guard GNPA and spot fraud spikes early.
              </p>
            </div>
            <span className="text-[11px] text-slate-500">Top {data.branch_monitor.length} active markets</span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500 text-[11px] font-medium border-b border-slate-200">
                <tr>
                  <th className="text-left px-5 py-2.5">City / Tier</th>
                  <th className="text-center px-3 py-2.5">Loans</th>
                  <th className="text-right px-3 py-2.5">Exposure</th>
                  <th className="text-center px-3 py-2.5">Approved %</th>
                  <th className="text-center px-3 py-2.5">Avg PD</th>
                  <th className="text-center px-3 py-2.5">Fraud Flags</th>
                  <th className="text-left px-3 py-2.5">Recommended Action</th>
                  <th className="text-right px-5 py-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.branch_monitor.map((m: any) => (
                  <tr key={m.city} className="hover:bg-slate-50/70">
                    <td className="px-5 py-2.5 font-medium text-slate-900">
                      {m.city} <span className="text-[10px] text-slate-400 font-normal uppercase ml-1">{m.city_tier}</span>
                    </td>
                    <td className="px-3 py-2.5 text-center tabular-nums">{m.count}</td>
                    <td className="px-3 py-2.5 text-right tabular-nums text-slate-700">{inr(m.exposure_inr, true)}</td>
                    <td className="px-3 py-2.5 text-center tabular-nums">{m.approve_pct}%</td>
                    <td className="px-3 py-2.5 text-center tabular-nums font-medium">{m.avg_pd_pct}%</td>
                    <td className="px-3 py-2.5 text-center tabular-nums">
                      {m.fraud_hits > 0 ? <span className="font-semibold text-red-700">{m.fraud_hits}</span> : <span className="text-slate-400">0</span>}
                    </td>
                    <td className="px-3 py-2.5 text-[11px] text-slate-600">{m.action}</td>
                    <td className="px-5 py-2.5 text-right">
                      <span
                        className={`px-2 py-0.5 rounded border text-[10px] font-semibold ${
                          m.alert === "HIGH_ALERT"
                            ? "bg-red-50 text-red-800 border-red-200"
                            : m.alert === "WATCH"
                            ? "bg-amber-50 text-amber-800 border-amber-200"
                            : "bg-emerald-50 text-emerald-800 border-emerald-200"
                        }`}
                      >
                        {m.alert === "HIGH_ALERT" ? "High Alert" : m.alert === "WATCH" ? "Watch" : "Healthy"}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Recent Applications */}
      <div className="card overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Recent Loan Applications</h2>
            <p className="text-xs text-slate-500 mt-0.5">Select any application to view full credit assessment, policy checks, and documents.</p>
          </div>
          <button
            onClick={() => onNavigate("applications")}
            className="text-xs font-semibold text-[#B91C1C] hover:text-[#991B1B] flex items-center gap-1"
          >
            View all <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="bg-slate-50 text-slate-500 text-[11px] font-medium border-b border-slate-200">
              <tr>
                <th className="text-left px-5 py-2.5">Applicant</th>
                <th className="text-left px-3 py-2.5">Loan Type</th>
                <th className="text-right px-3 py-2.5">Amount</th>
                <th className="text-left px-3 py-2.5">Property Title</th>
                <th className="text-center px-3 py-2.5">Score (Grade)</th>
                <th className="text-center px-3 py-2.5">LTV / FOIR</th>
                <th className="text-center px-3 py-2.5">Video Call</th>
                <th className="text-right px-5 py-2.5">Decision</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.recent_applications.map((a: any) => (
                <tr
                  key={a.app_ref}
                  onClick={() => onOpenApp(a.app_ref)}
                  className="hover:bg-slate-50 cursor-pointer transition-colors"
                >
                  <td className="px-5 py-3">
                    <div className="font-medium text-slate-900">{a.applicant_name}</div>
                    <div className="text-[11px] text-slate-400">{a.app_ref} · {a.city}</div>
                  </td>
                  <td className="px-3 py-3 text-slate-600">
                    {a.product_type === "HL" ? "Home Loan" : "LAP"} · {a.segment === "senp" ? "Self-Employed" : "Salaried"}
                  </td>
                  <td className="px-3 py-3 text-right font-medium text-slate-900 tabular-nums">{inr(a.loan_amount, true)}</td>
                  <td className="px-3 py-3 text-slate-600">{collateralLabel(a.collateral_type)}</td>
                  <td className="px-3 py-3 text-center tabular-nums text-slate-800">
                    <span className="font-semibold">{a.scorecard_score}</span> ({a.risk_band})
                  </td>
                  <td className="px-3 py-3 text-center tabular-nums text-slate-600">
                    {(a.effective_ltv * 100).toFixed(0)}% / {(a.effective_foir * 100).toFixed(0)}%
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
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
