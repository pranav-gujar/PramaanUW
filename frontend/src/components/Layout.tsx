import React from "react";
import {
  Home,
  FilePlus2,
  FolderOpen,
  ClipboardCheck,
  SlidersHorizontal,
  ShieldCheck,
  BarChart2,
  LogOut,
} from "lucide-react";
import { AuthUser } from "../pages/AuthPage";
import { BrandLogo, OfficialFooter } from "./Brand";

export type RouteKey =
  | "overview"
  | "apply"
  | "applications"
  | "detail"
  | "refer"
  | "policy"
  | "audit"
  | "models";

interface LayoutProps {
  user: AuthUser;
  onLogout: () => void;
  active: RouteKey;
  onNavigate: (route: RouteKey) => void;
  referCount?: number;
  pendingProposals?: number;
  auditValid?: boolean;
  children: React.ReactNode;
}

const ROLE_LABELS: Record<string, string> = {
  borrower: "Borrower",
  officer: "Credit Officer",
  admin: "Risk Head",
};

export const Layout: React.FC<LayoutProps> = ({
  user,
  onLogout,
  active,
  onNavigate,
  referCount = 0,
  pendingProposals = 0,
  auditValid = true,
  children,
}) => {
  const isStaff = user.role === "officer" || user.role === "admin";
  const isAdmin = user.role === "admin";

  const navGroups: { heading: string; items: { key: RouteKey; label: string; icon: React.ReactNode; badge?: number; show: boolean }[] }[] = [
    {
      heading: "Underwriting",
      items: [
        { key: "overview", label: "Dashboard", icon: <Home className="w-4 h-4" />, show: isStaff },
        { key: "apply", label: "New Loan Application", icon: <FilePlus2 className="w-4 h-4" />, show: true },
        { key: "applications", label: isStaff ? "All Applications" : "My Applications", icon: <FolderOpen className="w-4 h-4" />, show: true },
        { key: "refer", label: "Manual Review Queue", icon: <ClipboardCheck className="w-4 h-4" />, badge: referCount || undefined, show: isStaff },
      ],
    },
    {
      heading: "Governance",
      items: [
        { key: "policy", label: "Credit Policy & Rules", icon: <SlidersHorizontal className="w-4 h-4" />, badge: isAdmin && pendingProposals ? pendingProposals : undefined, show: isStaff },
        { key: "audit", label: "Audit History", icon: <ShieldCheck className="w-4 h-4" />, show: isAdmin },
        { key: "models", label: "Risk Model & Compliance", icon: <BarChart2 className="w-4 h-4" />, show: isAdmin },
      ],
    },
  ];

  return (
    <div className="min-h-screen flex bg-[#F9FAFB]">
      <aside className="w-64 shrink-0 bg-white border-r border-slate-200 flex flex-col sticky top-0 h-screen">
        <div className="px-5 py-5 border-b border-slate-200">
          <div className="flex items-center gap-2.5">
            <BrandLogo size="sm" />
            <div>
              <div className="font-semibold text-slate-900 text-sm leading-tight">PramaanUW</div>
              <div className="text-[11px] text-slate-500">Mortgage Underwriting Portal</div>
            </div>
          </div>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-5 overflow-y-auto">
          {navGroups.map((group) => {
            const visible = group.items.filter((i) => i.show);
            if (!visible.length) return null;
            return (
              <div key={group.heading}>
                <div className="px-3 mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                  {group.heading}
                </div>
                <div className="space-y-0.5">
                  {visible.map((item) => {
                    const isActive = active === item.key || (active === "detail" && item.key === "applications");
                    return (
                      <button
                        key={item.key}
                        onClick={() => onNavigate(item.key)}
                        className={`w-full flex items-center justify-between px-3 py-2 rounded-md text-[13px] transition-colors ${
                          isActive
                            ? "bg-red-50 text-[#B91C1C] font-semibold"
                            : "text-slate-600 hover:bg-slate-50 hover:text-slate-900 font-medium"
                        }`}
                      >
                        <span className="flex items-center gap-2.5">
                          <span className={isActive ? "text-[#B91C1C]" : "text-slate-400"}>{item.icon}</span>
                          {item.label}
                        </span>
                        {item.badge !== undefined && (
                          <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold tabular-nums bg-amber-50 text-amber-800 border border-amber-200">
                            {item.badge}
                          </span>
                        )}
                      </button>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </nav>

        <div className="p-4 border-t border-slate-200 space-y-3">
          <div className="text-[11px] space-y-1">
            <div className="font-semibold text-slate-900 truncate">{user.full_name}</div>
            <div className="flex items-center justify-between text-slate-500">
              <span className="truncate">{ROLE_LABELS[user.role] || user.role}</span>
              {isAdmin && (
                <span className={auditValid ? "text-emerald-700 font-medium" : "text-red-700 font-medium"}>
                  {auditValid ? "Audit OK" : "Check"}
                </span>
              )}
            </div>
          </div>
          <button onClick={onLogout} className="btn-secondary w-full py-1.5 text-xs">
            <LogOut className="w-3.5 h-3.5" /> Sign Out
          </button>
        </div>
      </aside>

      <main className="flex-1 min-w-0 bg-[#F9FAFB] flex flex-col">
        <header className="bg-white border-b border-slate-200 px-8 py-3 flex items-center justify-between sticky top-0 z-10">
          <div className="text-xs text-slate-500">
            Hero Housing Finance · Home Loans & Loan Against Property
          </div>
          <button onClick={() => onNavigate("apply")} className="btn-primary">
            <FilePlus2 className="w-3.5 h-3.5" /> New Loan Application
          </button>
        </header>
        <div className="flex-1 max-w-[1320px] w-full mx-auto px-8 py-6">{children}</div>
        <OfficialFooter />
      </main>
    </div>
  );
};
