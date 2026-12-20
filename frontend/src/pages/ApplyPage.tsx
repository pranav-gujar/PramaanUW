import React, { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Download, FileUp, Loader2, Search, ShieldAlert } from "lucide-react";
import { API } from "../api/client";
import { inr } from "../utils/format";
import { AuthUser } from "./AuthPage";

const DEFAULT_FORM = {
  applicant_name: "Aarav Kulkarni",
  pan: "ABCPK4821D",
  phone: "9822014567",
  email: "aarav.kulkarni@example.in",
  age: 32,
  gender: "Male",
  pincode: "411045",
  state: "Maharashtra",
  bank_ifsc: "HDFC0001248",
  bank_name: "",
  bank_branch: "",
  city: "Pune",
  city_tier: "tier2",
  segment: "salaried",
  vintage_months: 54,
  employer_or_business: "TechSpark Systems Pvt Ltd",
  device_fingerprint: "DEV-AARAV-PUNE-01",
  product_type: "HL",
  loan_purpose: "home_purchase",
  first_home_pmay_flag: true,
  existing_lender_rate_pct: 11.25,
  loan_amount: 2650000,
  tenure_months: 240,
  declared_monthly_income: 82000,
  existing_monthly_emi: 14500,
  declared_gst_monthly_turnover: 0,
  collateral_asset_id: "CERSAI-PN-RERA-9012",
  collateral_type: "rera_flat",
  property_use: "residential",
  property_agreement_value: 3400000,
  stamp_duty_registration: 238000,
  property_city: "Pune",
  aa_consent_granted: true,
  dpdp_consent_accepted: true,
  uploaded_document_id: null as number | null,
  cibil_score_override: 782,
  dpd_12m_override: 0,
  enquiries_6m_override: 1,
  cersai_clear_override: true,
  rera_verified_override: true,
  avm_value_override: 3350000,
  aa_verified_income_override: 82000,
  aa_abb_override: 158000,
  aa_bounces_override: 0,
  aa_cash_deposit_pct_override: 4.0,
};

export const ApplyPage: React.FC<{ user?: AuthUser; onCompleted: (appRef: string) => void }> = ({ user, onCompleted }) => {
  const [presets, setPresets] = useState<any[]>([]);
  const [sampleDocs, setSampleDocs] = useState<any[]>([]);
  const [form, setForm] = useState<any>({
    ...DEFAULT_FORM,
    ...(user?.role === "borrower" ? { applicant_name: user.full_name, email: user.email, phone: user.phone || DEFAULT_FORM.phone } : {}),
  });
  const [activePreset, setActivePreset] = useState<string>("");
  const [docInfo, setDocInfo] = useState<any>(null);
  const [uploading, setUploading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [pinMsg, setPinMsg] = useState("");
  const [ifscMsg, setIfscMsg] = useState("");

  const handlePinLookup = async () => {
    setPinMsg("Looking up PIN…");
    try {
      const r = await API.lookupPin(form.pincode);
      if (r.found) {
        setForm((prev: any) => ({ ...prev, city: r.city, state: r.state, city_tier: r.city_tier }));
        setPinMsg(`${r.city}, ${r.state} (${r.source === "LIVE_INDIA_POST_API" ? "Live India Post API" : "Cached"})`);
      } else {
        setPinMsg(r.error || "PIN not found.");
      }
    } catch {
      setPinMsg("Lookup unavailable.");
    }
  };

  const handleIfscLookup = async () => {
    setIfscMsg("Looking up IFSC…");
    try {
      const r = await API.lookupIfsc(form.bank_ifsc);
      if (r.found) {
        setForm((prev: any) => ({ ...prev, bank_name: r.bank_name, bank_branch: r.branch }));
        setIfscMsg(`${r.bank_name} — ${r.branch} (Live IFSC API)`);
      } else {
        setIfscMsg(r.error || "IFSC not found.");
      }
    } catch {
      setIfscMsg("Lookup unavailable.");
    }
  };

  useEffect(() => {
    API.presets().then(setPresets).catch(() => {});
    API.sampleDocs().then(setSampleDocs).catch(() => {});
  }, []);

  const setField = (k: string, v: any) => setForm((prev: any) => ({ ...prev, [k]: v }));

  const applyPreset = async (p: any) => {
    setError("");
    setActivePreset(p.id);
    setForm((prev: any) => ({
      ...DEFAULT_FORM,
      ...p.payload,
      pincode: p.payload.pincode || prev.pincode || "",
      state: p.payload.state || prev.state || "",
      bank_ifsc: p.payload.bank_ifsc || prev.bank_ifsc || "",
      uploaded_document_id: null,
    }));
    setDocInfo(null);
    if (p.sample_doc_filename) {
      setUploading(true);
      try {
        const res = await API.attachSampleDoc(p.sample_doc_filename);
        setDocInfo(res);
        setForm((prev: any) => ({ ...prev, uploaded_document_id: res.id }));
      } catch (e: any) {
        setError(e.message);
      } finally {
        setUploading(false);
      }
    }
  };

  const handleFileUpload = async (file: File) => {
    setError("");
    setUploading(true);
    try {
      const res = await API.uploadDoc(file);
      setDocInfo(res);
      setField("uploaded_document_id", res.id);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setUploading(false);
    }
  };

  const handleAttachSample = async (filename: string) => {
    setError("");
    setUploading(true);
    try {
      const res = await API.attachSampleDoc(filename);
      setDocInfo(res);
      setField("uploaded_document_id", res.id);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setUploading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const res = await API.underwrite({
        ...form,
        age: Number(form.age),
        vintage_months: Number(form.vintage_months),
        loan_amount: Number(form.loan_amount),
        tenure_months: Number(form.tenure_months),
        declared_monthly_income: Number(form.declared_monthly_income),
        existing_monthly_emi: Number(form.existing_monthly_emi),
        declared_gst_monthly_turnover: Number(form.declared_gst_monthly_turnover || 0),
        property_agreement_value: Number(form.property_agreement_value),
        stamp_duty_registration: Number(form.stamp_duty_registration || 0),
        loan_purpose: form.product_type === "LAP" ? "lap" : form.loan_purpose,
        existing_lender_rate_pct:
          form.loan_purpose === "balance_transfer" ? Number(form.existing_lender_rate_pct || 11.25) : null,
      });
      onCompleted(res.app_ref);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setSubmitting(false);
    }
  };

  const cleanLabel = (badge: string) => {
    if (badge === "STP APPROVE") return "Approved Case";
    if (badge === "HYBRID / VIDEO PD") return "Self-Employed";
    if (badge === "RBI ₹10L RULE") return "Affordable HL";
    if (badge === "STEALTH FRAUD") return "Tampered Statement";
    if (badge === "LEGAL/TECH REFER") return "Lal Dora Title";
    if (badge === "CERSAI / RING") return "Duplicate Property";
    return badge;
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900 tracking-tight">New Loan Application</h1>
        <p className="text-xs text-slate-500 mt-1">
          Enter borrower, loan, and property details, attach a bank statement PDF, and submit for instant credit assessment.
        </p>
      </div>

      {/* Sample Profiles */}
      <div className="card p-5">
        <div className="text-xs font-semibold text-slate-900 mb-1">Load a Sample Applicant</div>
        <p className="text-[11px] text-slate-500 mb-3">
          Quickly populate the form with realistic loan profiles (including attached sample bank statements where applicable).
        </p>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2.5">
          {presets.map((p) => (
            <button
              key={p.id}
              type="button"
              onClick={() => applyPreset(p)}
              className={`text-left p-3 rounded-md border transition-colors ${
                activePreset === p.id
                  ? "border-[#B91C1C] bg-red-50/40"
                  : "border-slate-200 hover:border-slate-300 bg-white"
              }`}
            >
              <div className="flex items-center justify-between gap-2 mb-1">
                <span className="text-xs font-semibold text-slate-900 truncate">{p.title}</span>
                <span className="shrink-0 text-[10px] font-medium px-1.5 py-0.5 rounded bg-slate-100 text-slate-600">
                  {cleanLabel(p.badge)}
                </span>
              </div>
              <div className="text-[11px] text-slate-500 leading-snug">{p.subtitle}</div>
            </button>
          ))}
        </div>
      </div>

      <form onSubmit={handleSubmit} className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="lg:col-span-2 space-y-5">
          {/* 1. Loan Details */}
          <div className="card p-5 space-y-4">
            <h2 className="text-sm font-semibold text-slate-900 pb-2 border-b border-slate-100">1. Loan & Income Details</h2>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3.5 text-xs">
              <label className="block">
                <span className="text-slate-600 font-medium">Loan Product</span>
                <select value={form.product_type} onChange={(e) => setField("product_type", e.target.value)} className="field-input">
                  <option value="HL">Home Loan</option>
                  <option value="LAP">Loan Against Property</option>
                </select>
              </label>
              <label className="block">
                <span className="text-slate-600 font-medium">Employment Type</span>
                <select value={form.segment} onChange={(e) => setField("segment", e.target.value)} className="field-input">
                  <option value="salaried">Salaried</option>
                  <option value="senp">Self-Employed</option>
                </select>
              </label>
              <label className="block">
                <span className="text-slate-600 font-medium">Loan Amount (₹)</span>
                <input type="number" value={form.loan_amount} onChange={(e) => setField("loan_amount", e.target.value)} className="field-input tabular-nums" />
              </label>
              <label className="block">
                <span className="text-slate-600 font-medium">Tenure (Months)</span>
                <input type="number" value={form.tenure_months} onChange={(e) => setField("tenure_months", e.target.value)} className="field-input tabular-nums" />
              </label>
              <label className="block">
                <span className="text-slate-600 font-medium">Monthly Income (₹)</span>
                <input type="number" value={form.declared_monthly_income} onChange={(e) => setField("declared_monthly_income", e.target.value)} className="field-input tabular-nums" />
              </label>
              <label className="block">
                <span className="text-slate-600 font-medium">Existing Monthly EMI (₹)</span>
                <input type="number" value={form.existing_monthly_emi} onChange={(e) => setField("existing_monthly_emi", e.target.value)} className="field-input tabular-nums" />
              </label>
              <label className="block col-span-2">
                <span className="text-slate-600 font-medium">Monthly GST Turnover (Self-Employed only)</span>
                <input type="number" value={form.declared_gst_monthly_turnover} onChange={(e) => setField("declared_gst_monthly_turnover", e.target.value)} className="field-input tabular-nums" />
              </label>
              {form.product_type === "HL" && (
                <>
                  <label className="block col-span-2">
                    <span className="text-slate-600 font-medium">Loan Purpose</span>
                    <select value={form.loan_purpose} onChange={(e) => setField("loan_purpose", e.target.value)} className="field-input">
                      <option value="home_purchase">Home Purchase</option>
                      <option value="self_construction">Self-Construction (Milestone Tranches)</option>
                      <option value="balance_transfer">Balance Transfer + Top-Up</option>
                      <option value="home_extension">Home Extension / Renovation</option>
                    </select>
                  </label>
                  {form.loan_purpose === "balance_transfer" ? (
                    <label className="block col-span-2">
                      <span className="text-slate-600 font-medium">Current Lender Interest Rate (% p.a.)</span>
                      <input type="number" step="0.05" value={form.existing_lender_rate_pct} onChange={(e) => setField("existing_lender_rate_pct", e.target.value)} className="field-input tabular-nums" />
                    </label>
                  ) : (
                    <label className="flex items-center gap-2 text-slate-600 col-span-2 pt-5 cursor-pointer">
                      <input type="checkbox" checked={form.first_home_pmay_flag} onChange={(e) => setField("first_home_pmay_flag", e.target.checked)} className="accent-[#B91C1C]" />
                      First-time home buyer (check PMAY subsidy eligibility)
                    </label>
                  )}
                </>
              )}
            </div>
          </div>

          {/* 2. Applicant Details */}
          <div className="card p-5 space-y-4">
            <h2 className="text-sm font-semibold text-slate-900 pb-2 border-b border-slate-100">2. Applicant Information</h2>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3.5 text-xs">
              <label className="block col-span-2">
                <span className="text-slate-600 font-medium">Full Name</span>
                <input type="text" value={form.applicant_name} onChange={(e) => setField("applicant_name", e.target.value)} className="field-input" />
              </label>
              <label className="block">
                <span className="text-slate-600 font-medium">PAN Number</span>
                <input type="text" value={form.pan} onChange={(e) => setField("pan", e.target.value.toUpperCase())} className="field-input font-mono uppercase" />
              </label>
              <label className="block">
                <span className="text-slate-600 font-medium">Mobile Number</span>
                <input type="text" value={form.phone} onChange={(e) => setField("phone", e.target.value)} className="field-input font-mono" />
              </label>
              <label className="block">
                <span className="text-slate-600 font-medium">Age (Years)</span>
                <input type="number" value={form.age} onChange={(e) => setField("age", e.target.value)} className="field-input" />
              </label>
              <label className="block">
                <span className="text-slate-600 font-medium">Work / Business Vintage (Months)</span>
                <input type="number" value={form.vintage_months} onChange={(e) => setField("vintage_months", e.target.value)} className="field-input" />
              </label>
              <label className="block">
                <span className="text-slate-600 font-medium">City</span>
                <input type="text" value={form.city} onChange={(e) => setField("city", e.target.value)} className="field-input" />
              </label>
              <label className="block">
                <span className="text-slate-600 font-medium">City Tier</span>
                <select value={form.city_tier} onChange={(e) => setField("city_tier", e.target.value)} className="field-input">
                  <option value="tier1">Tier 1</option>
                  <option value="tier2">Tier 2</option>
                  <option value="tier3">Tier 3</option>
                </select>
              </label>
              <div className="col-span-2">
                <span className="text-slate-600 font-medium">PIN Code (Live India Post Lookup)</span>
                <div className="flex gap-2 mt-1">
                  <input value={form.pincode} onChange={(e) => setField("pincode", e.target.value)} maxLength={6} className="rounded-md border border-slate-300 px-3 py-2 text-xs font-mono flex-1" placeholder="e.g. 411045" />
                  <button type="button" onClick={handlePinLookup} className="btn-secondary px-3"><Search className="w-3.5 h-3.5" /> Lookup</button>
                </div>
                {pinMsg && <div className="text-[10px] text-emerald-700 mt-1">{pinMsg}</div>}
              </div>
              <div className="col-span-2">
                <span className="text-slate-600 font-medium">Bank IFSC (Live Branch Lookup)</span>
                <div className="flex gap-2 mt-1">
                  <input value={form.bank_ifsc} onChange={(e) => setField("bank_ifsc", e.target.value.toUpperCase())} maxLength={11} className="rounded-md border border-slate-300 px-3 py-2 text-xs font-mono uppercase flex-1" placeholder="e.g. HDFC0001248" />
                  <button type="button" onClick={handleIfscLookup} className="btn-secondary px-3"><Search className="w-3.5 h-3.5" /> Verify</button>
                </div>
                {ifscMsg && <div className="text-[10px] text-emerald-700 mt-1">{ifscMsg}</div>}
              </div>
            </div>
          </div>

          {/* 3. Property Details */}
          <div className="card p-5 space-y-4">
            <h2 className="text-sm font-semibold text-slate-900 pb-2 border-b border-slate-100">3. Property & Collateral Details</h2>
            <div className="grid grid-cols-2 md:grid-cols-3 gap-3.5 text-xs">
              <label className="block">
                <span className="text-slate-600 font-medium">Title Type</span>
                <select value={form.collateral_type} onChange={(e) => setField("collateral_type", e.target.value)} className="field-input">
                  <option value="rera_flat">RERA Registered Flat</option>
                  <option value="freehold">Freehold Property</option>
                  <option value="society_patta">Society Patta</option>
                  <option value="gram_panchayat">Gram Panchayat</option>
                  <option value="lal_dora">Lal Dora</option>
                </select>
              </label>
              <label className="block">
                <span className="text-slate-600 font-medium">Property Usage</span>
                <select value={form.property_use} onChange={(e) => setField("property_use", e.target.value)} className="field-input">
                  <option value="residential">Residential</option>
                  <option value="commercial">Commercial / Mixed-Use</option>
                </select>
              </label>
              <label className="block">
                <span className="text-slate-600 font-medium">CERSAI Property ID</span>
                <input type="text" value={form.collateral_asset_id} onChange={(e) => setField("collateral_asset_id", e.target.value)} className="field-input font-mono" />
              </label>
              <label className="block">
                <span className="text-slate-600 font-medium">Agreement Value (₹)</span>
                <input type="number" value={form.property_agreement_value} onChange={(e) => setField("property_agreement_value", e.target.value)} className="field-input tabular-nums" />
              </label>
              <label className="block">
                <span className="text-slate-600 font-medium">Stamp Duty & Registration (₹)</span>
                <input type="number" value={form.stamp_duty_registration} onChange={(e) => setField("stamp_duty_registration", e.target.value)} className="field-input tabular-nums" />
              </label>
              <label className="block">
                <span className="text-slate-600 font-medium">CIBIL Credit Score</span>
                <input
                  type="number"
                  value={form.cibil_score_override ?? ""}
                  onChange={(e) => setField("cibil_score_override", e.target.value ? Number(e.target.value) : null)}
                  className="field-input tabular-nums"
                />
              </label>
            </div>
            {Number(form.property_agreement_value) <= 1000000 && form.product_type === "HL" && (
              <div className="p-3 rounded-md bg-sky-50 border border-sky-200 text-xs text-sky-900">
                <strong>RBI Affordable Housing Rule:</strong> Property value is ₹10,00,000 or less, so stamp duty and registration ({inr(Number(form.stamp_duty_registration))}) are included in the loan-to-value calculation.
              </div>
            )}
          </div>
        </div>

        {/* Right Column: Bank Statement Upload & Submit */}
        <div className="space-y-4">
          <div className="card p-5 space-y-3.5">
            <h2 className="text-sm font-semibold text-slate-900 pb-2 border-b border-slate-100">4. Bank Statement Verification</h2>
            <p className="text-[11px] text-slate-500 leading-relaxed">
              Upload a digital PDF bank statement. The system reads every transaction row, inspects file metadata, and verifies that the running balance math adds up correctly.
            </p>

            <label className="flex flex-col items-center justify-center border border-dashed border-slate-300 hover:border-[#B91C1C] rounded-md p-5 cursor-pointer bg-slate-50 transition-colors">
              {uploading ? (
                <Loader2 className="w-5 h-5 text-[#B91C1C] animate-spin" />
              ) : (
                <FileUp className="w-5 h-5 text-slate-400" />
              )}
              <span className="text-xs font-medium text-slate-700 mt-2">
                {uploading ? "Analyzing PDF…" : "Upload Bank Statement (PDF)"}
              </span>
              <span className="text-[10px] text-slate-400 mt-0.5">Checks metadata & running balance math</span>
              <input
                type="file"
                accept="application/pdf"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) handleFileUpload(f);
                }}
              />
            </label>

            <div className="space-y-1.5">
              <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">Or attach a sample statement</div>
              {sampleDocs.map((s) => (
                <div key={s.filename} className="flex items-center justify-between gap-2 px-3 py-2 rounded-md border border-slate-200 bg-white text-[11px]">
                  <button type="button" onClick={() => handleAttachSample(s.filename)} className="text-left flex-1 min-w-0 hover:text-[#B91C1C]">
                    <div className="font-medium text-slate-800 truncate">{s.title}</div>
                    <div className="text-[10px] text-slate-400 truncate">{s.description}</div>
                  </button>
                  <a href={`/api/sample-docs/${encodeURIComponent(s.filename)}/download`} title="Download sample PDF" className="text-slate-400 hover:text-slate-700 p-1">
                    <Download className="w-3.5 h-3.5" />
                  </a>
                </div>
              ))}
            </div>

            {docInfo && (
              <div
                className={`p-3 rounded-md border text-[11px] space-y-1.5 ${
                  docInfo.overall_tamper_flag
                    ? "bg-red-50 border-red-200 text-red-900"
                    : "bg-emerald-50 border-emerald-200 text-emerald-900"
                }`}
              >
                <div className="flex items-center gap-1.5 font-semibold">
                  {docInfo.overall_tamper_flag ? (
                    <ShieldAlert className="w-4 h-4 text-red-700" />
                  ) : (
                    <CheckCircle2 className="w-4 h-4 text-emerald-700" />
                  )}
                  {docInfo.stealth_math_tamper_flag
                    ? "Balance mismatch detected (metadata clean)"
                    : docInfo.overall_tamper_flag
                    ? "Document tampering detected"
                    : "Statement verified cleanly"}
                </div>
                <div className="text-[10px] truncate opacity-80">{docInfo.filename}</div>
                <div className="grid grid-cols-2 gap-1 text-[10px]">
                  <span>Transactions: <strong>{docInfo.txn_count}</strong></span>
                  <span>Math errors: <strong>{docInfo.balance_mismatch_count}</strong></span>
                  <span>Metadata flag: <strong>{docInfo.metadata_tamper_flag ? "Yes" : "No"}</strong></span>
                  <span>Est. income: <strong>{inr(docInfo.summary?.estimated_monthly_income)}</strong></span>
                </div>
              </div>
            )}
          </div>

          {error && (
            <div className="p-3 rounded-md bg-red-50 border border-red-200 text-xs text-red-800 flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              {error}
            </div>
          )}

          <div className="card p-4 space-y-2.5 text-xs">
            <div className="font-semibold text-slate-900">Live Eligibility Estimate</div>
            {(() => {
              const amt = Number(form.loan_amount) || 0;
              const n = Math.max(12, Number(form.tenure_months) || 120);
              const rate = form.product_type === "HL" ? 9.25 : 11.25;
              const r = rate / 100 / 12;
              const emi = amt > 0 ? Math.round((amt * r * Math.pow(1 + r, n)) / (Math.pow(1 + r, n) - 1)) : 0;
              const inc = Math.max(1, Number(form.declared_monthly_income) || 1);
              const foir = ((Number(form.existing_monthly_emi) || 0) + emi) / inc * 100;
              const hcMap: Record<string, number> = { rera_flat: 0, freehold: 0.03, society_patta: 0.08, gram_panchayat: 0.12, lal_dora: 0.15 };
              const propVal = Number(form.property_agreement_value) || 1;
              const incStamp = form.product_type === "HL" && propVal <= 1000000;
              const baseVal = (propVal + (incStamp ? Number(form.stamp_duty_registration) || 0 : 0)) * (1 - (hcMap[form.collateral_type] ?? 0));
              const ltv = (amt / Math.max(1, baseVal)) * 100;
              return (
                <div className="grid grid-cols-3 gap-2 text-center tabular-nums">
                  <div className="p-2 rounded bg-slate-50 border border-slate-200">
                    <div className="text-[10px] text-slate-500">Est. EMI</div>
                    <div className="font-semibold text-slate-900 mt-0.5">{inr(emi)}</div>
                  </div>
                  <div className="p-2 rounded bg-slate-50 border border-slate-200">
                    <div className="text-[10px] text-slate-500">Est. LTV</div>
                    <div className={`font-semibold mt-0.5 ${ltv > 90 ? "text-red-700" : "text-slate-900"}`}>{ltv.toFixed(1)}%</div>
                  </div>
                  <div className="p-2 rounded bg-slate-50 border border-slate-200">
                    <div className="text-[10px] text-slate-500">Est. FOIR</div>
                    <div className={`font-semibold mt-0.5 ${foir > 60 ? "text-red-700" : foir > 50 ? "text-amber-700" : "text-emerald-700"}`}>{foir.toFixed(1)}%</div>
                  </div>
                </div>
              );
            })()}
            <div className="text-[10px] text-slate-500">
              Calculated at base {form.product_type === "HL" ? "9.25%" : "11.25%"} p.a.; final rate adjusts to your credit risk grade.
            </div>
          </div>

          <label className="card p-3.5 flex items-start gap-2.5 text-[11px] text-slate-600 cursor-pointer">
            <input
              type="checkbox"
              checked={form.dpdp_consent_accepted}
              onChange={(e) => setField("dpdp_consent_accepted", e.target.checked)}
              className="mt-0.5 accent-[#B91C1C]"
            />
            <span>
              <strong className="text-slate-800">DPDP Act 2023 Consent:</strong> I authorize purpose-limited processing of my income, credit bureau, KYC, and property records solely for this loan assessment. I may revoke consent later from the application page.
            </span>
          </label>

          <button type="submit" disabled={submitting || !form.dpdp_consent_accepted} className="btn-primary w-full py-2.5 text-sm">
            {submitting && <Loader2 className="w-4 h-4 animate-spin" />}
            {submitting ? "Evaluating Application…" : "Submit for Credit Assessment"}
          </button>
        </div>
      </form>
    </div>
  );
};
