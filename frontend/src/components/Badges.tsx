import React from "react";
import { CheckCircle2, Clock, XCircle } from "lucide-react";

export const OutcomeBadge: React.FC<{ outcome: string; size?: "sm" | "md" }> = ({ outcome, size = "sm" }) => {
  const label =
    outcome === "APPROVE" ? "Approved" : outcome === "REFER" ? "Under Review" : outcome === "REJECT" ? "Declined" : outcome;
  const cls =
    outcome === "APPROVE"
      ? "bg-emerald-50 text-emerald-800 border-emerald-200"
      : outcome === "REFER"
      ? "bg-amber-50 text-amber-800 border-amber-200"
      : "bg-red-50 text-red-800 border-red-200";
  const Icon = outcome === "APPROVE" ? CheckCircle2 : outcome === "REFER" ? Clock : XCircle;
  const pad = size === "md" ? "px-3 py-1 text-xs font-semibold gap-1.5" : "px-2 py-0.5 text-[11px] font-medium gap-1";
  return (
    <span className={`inline-flex items-center rounded border ${cls} ${pad}`}>
      <Icon className={size === "md" ? "w-3.5 h-3.5" : "w-3 h-3"} />
      {label}
    </span>
  );
};

export const ModeBadge: React.FC<{ mode: string }> = ({ mode }) => {
  const isLive = mode === "LIVE_ENGINE" || mode === "LIVE";
  return (
    <span
      className={`inline-flex items-center rounded px-2 py-0.5 text-[10px] font-medium border ${
        isLive
          ? "bg-emerald-50 text-emerald-800 border-emerald-200"
          : "bg-slate-50 text-slate-600 border-slate-200"
      }`}
    >
      {isLive ? "Live System" : "Simulated External API"}
    </span>
  );
};

export const StatusPill: React.FC<{ status: string }> = ({ status }) => {
  const cls =
    status === "PASS" || status === "SUCCESS" || status === "CONVERGED"
      ? "bg-emerald-50 text-emerald-800 border-emerald-200"
      : status === "WARN" || status === "FALLBACK" || status === "TIMEOUT" || status === "DIVERGED_REFER"
      ? "bg-amber-50 text-amber-800 border-amber-200"
      : status === "SKIPPED"
      ? "bg-slate-50 text-slate-500 border-slate-200"
      : "bg-red-50 text-red-800 border-red-200";
  const text =
    status === "PASS"
      ? "Pass"
      : status === "WARN"
      ? "Review"
      : status === "FAIL"
      ? "Fail"
      : status === "SUCCESS"
      ? "Connected"
      : status === "FALLBACK"
      ? "Fallback"
      : status === "TIMEOUT"
      ? "Timeout"
      : status === "SKIPPED"
      ? "Skipped"
      : status === "CONVERGED"
      ? "Consistent"
      : status === "DIVERGED_REFER"
      ? "Diverged"
      : status;
  return <span className={`inline-flex items-center px-2 py-0.5 rounded border text-[11px] font-medium ${cls}`}>{text}</span>;
};

export const KpiCard: React.FC<{
  label: string;
  value: string;
  sub?: string;
  tone?: "default" | "emerald" | "amber" | "rose" | "brand";
  icon?: React.ReactNode;
}> = ({ label, value, sub, tone = "default" }) => {
  const valColor =
    tone === "emerald"
      ? "text-emerald-700"
      : tone === "amber"
      ? "text-amber-700"
      : tone === "rose" || tone === "brand"
      ? "text-red-700"
      : "text-slate-900";
  return (
    <div className="card p-5 flex flex-col justify-between gap-1.5">
      <div className="text-xs font-medium text-slate-500">{label}</div>
      <div className={`text-2xl font-semibold tracking-tight tabular-nums ${valColor}`}>{value}</div>
      {sub && <div className="text-[11px] text-slate-500 leading-relaxed">{sub}</div>}
    </div>
  );
};
