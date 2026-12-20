import React from "react";

export const BrandLogo: React.FC<{ size?: "sm" | "md" }> = ({ size = "sm" }) => {
  const dim = size === "md" ? "w-14 h-14" : "w-9 h-9";
  return (
    <img
      src="/pramaanuw-logo.png"
      alt="PramaanUW logo"
      className={`${dim} object-contain shrink-0 rounded-sm`}
    />
  );
};

export const OfficialFooter: React.FC = () => (
  <footer className="bg-white border-t border-slate-200 mt-10">
    <div className="max-w-[1320px] mx-auto px-8 py-6 grid grid-cols-1 md:grid-cols-4 gap-6 text-[11px] text-slate-600">
      <div className="space-y-2 md:col-span-2">
        <div className="flex items-center gap-2">
          <BrandLogo size="sm" />
          <div>
            <div className="font-semibold text-slate-900 text-xs">PramaanUW</div>
            <div className="text-[10px] text-slate-500">Mortgage Underwriting & Credit Governance Platform</div>
          </div>
        </div>
        <p className="text-[11px] text-slate-500 leading-relaxed max-w-md">
          Designed around RBI Consolidated Housing Finance Company Directions, April 2024 Key Fact Statement (KFS) norms, Fair Practices Code, PMLA/KYC standards, and DPDP Act 2023 consent principles.
        </p>
      </div>

      <div className="space-y-1.5">
        <div className="font-semibold text-slate-900 text-xs mb-2">Regulatory & Policies</div>
        <div>RBI Integrated Ombudsman (cms.rbi.org.in)</div>
        <div>Fair Practices Code (English & Hindi)</div>
        <div>Key Fact Statement & APR Disclosure</div>
        <div>DPDP Data Consent & Retention Policy</div>
      </div>

      <div className="space-y-1.5">
        <div className="font-semibold text-slate-900 text-xs mb-2">Grievance & Support</div>
        <div>Principal Nodal Officer (Reference Template)</div>
        <div className="text-slate-500">grievance@herohousingfinance.com</div>
        <div>Underwriting Desk: Mon–Sat, 9:30 AM – 6:30 PM</div>
        <div className="text-slate-500">Audit & Compliance Records Retained 5 Years</div>
      </div>
    </div>

    <div className="border-t border-slate-100 bg-slate-50/70">
      <div className="max-w-[1320px] mx-auto px-8 py-3 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 text-[10px] text-slate-500">
        <div>© 2026 PramaanUW · Built for the Hero Housing Fintech Challenge (i-Hack, E-Cell IIT Bombay).</div>
        <div>
          Prototype notice: External bureau, AA, CKYC, and CERSAI integrations operate in sandbox mode using calibrated sample records.
        </div>
      </div>
    </div>
  </footer>
);
