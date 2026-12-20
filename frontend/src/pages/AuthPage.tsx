import React, { useState } from "react";
import { AlertCircle, Loader2, ShieldCheck } from "lucide-react";
import { API, setToken } from "../api/client";
import { BrandLogo, OfficialFooter } from "../components/Brand";

export interface AuthUser {
  id: number;
  email: string;
  full_name: string;
  phone: string;
  role: "borrower" | "officer" | "admin";
}

export const AuthPage: React.FC<{ onAuthenticated: (user: AuthUser) => void }> = ({ onAuthenticated }) => {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res =
        mode === "login"
          ? await API.login(email, password)
          : await API.register({ full_name: fullName, email, phone, password });
      setToken(res.token);
      onAuthenticated(res.user);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const quickLogin = async (demoEmail: string, demoPw: string) => {
    setError("");
    setEmail(demoEmail);
    setPassword(demoPw);
    setLoading(true);
    try {
      const res = await API.login(demoEmail, demoPw);
      setToken(res.token);
      onAuthenticated(res.user);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F9FAFB] flex flex-col">
      <div className="flex-1 flex flex-col justify-center items-center px-4 py-10">
      <div className="w-full max-w-md space-y-6">
        {/* Brand */}
        <div className="text-center flex flex-col items-center">
          <div className="mb-3">
            <BrandLogo size="md" />
          </div>
          <h1 className="text-xl font-semibold text-slate-900">PramaanUW</h1>
          <p className="text-xs text-slate-500 mt-1">
            Hero Housing Finance · Mortgage Underwriting Portal
          </p>
        </div>

        {/* Pure White Auth Card */}
        <div className="card p-6 space-y-5">
          <div className="flex border-b border-slate-200">
            <button
              type="button"
              onClick={() => {
                setMode("login");
                setError("");
              }}
              className={`flex-1 pb-2.5 text-xs font-semibold border-b-2 transition-colors ${
                mode === "login" ? "border-[#B91C1C] text-[#B91C1C]" : "border-transparent text-slate-500"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setMode("register");
                setError("");
              }}
              className={`flex-1 pb-2.5 text-xs font-semibold border-b-2 transition-colors ${
                mode === "register" ? "border-[#B91C1C] text-[#B91C1C]" : "border-transparent text-slate-500"
              }`}
            >
              Borrower Registration
            </button>
          </div>

          <form onSubmit={submit} className="space-y-3.5 text-xs">
            {mode === "register" && (
              <>
                <label className="block">
                  <span className="text-slate-700 font-medium">Full Name</span>
                  <input required value={fullName} onChange={(e) => setFullName(e.target.value)} className="field-input" placeholder="e.g. Rohan Joshi" />
                </label>
                <label className="block">
                  <span className="text-slate-700 font-medium">Mobile Number</span>
                  <input value={phone} onChange={(e) => setPhone(e.target.value)} className="field-input" placeholder="10-digit mobile number" />
                </label>
              </>
            )}
            <label className="block">
              <span className="text-slate-700 font-medium">Email Address</span>
              <input required type="email" value={email} onChange={(e) => setEmail(e.target.value)} className="field-input" placeholder="you@example.in" />
            </label>
            <label className="block">
              <span className="text-slate-700 font-medium">Password</span>
              <input required type="password" minLength={6} value={password} onChange={(e) => setPassword(e.target.value)} className="field-input" placeholder="Minimum 6 characters" />
            </label>

            {error && (
              <div className="p-2.5 rounded-md bg-red-50 border border-red-200 text-red-800 text-[11px] flex items-center gap-2">
                <AlertCircle className="w-3.5 h-3.5 shrink-0" />
                {error}
              </div>
            )}

            <button type="submit" disabled={loading} className="btn-primary w-full py-2.5 text-xs">
              {loading && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
              {mode === "login" ? "Sign In to Portal" : "Create Borrower Account"}
            </button>
          </form>

          {mode === "login" && (
            <div className="pt-4 border-t border-slate-100 space-y-2">
              <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-400 text-center">
                Quick Access by Role
              </div>
              <div className="grid grid-cols-3 gap-2">
                <button
                  type="button"
                  onClick={() => quickLogin("borrower@demo.in", "Borrower@123")}
                  className="px-2 py-2 rounded-md border border-slate-200 hover:border-slate-400 bg-slate-50 text-[11px] text-center transition-colors"
                >
                  <div className="font-semibold text-slate-800">Borrower</div>
                  <div className="text-[10px] text-slate-500">Apply & track</div>
                </button>
                <button
                  type="button"
                  onClick={() => quickLogin("officer@pramaanuw.in", "Officer@123")}
                  className="px-2 py-2 rounded-md border border-slate-200 hover:border-slate-400 bg-slate-50 text-[11px] text-center transition-colors"
                >
                  <div className="font-semibold text-slate-800">Credit Officer</div>
                  <div className="text-[10px] text-slate-500">Review & propose</div>
                </button>
                <button
                  type="button"
                  onClick={() => quickLogin("admin@pramaanuw.in", "Admin@123")}
                  className="px-2 py-2 rounded-md border border-slate-200 hover:border-slate-400 bg-slate-50 text-[11px] text-center transition-colors"
                >
                  <div className="font-semibold text-slate-800">Risk Head</div>
                  <div className="text-[10px] text-slate-500">Full governance</div>
                </button>
              </div>
            </div>
          )}
        </div>

        <div className="flex items-center justify-center gap-1.5 text-[11px] text-slate-500">
          <ShieldCheck className="w-3.5 h-3.5 text-emerald-700" />
          Passwords salted & hashed (PBKDF2-SHA256) · Role-based access control
        </div>
      </div>
      </div>
      <OfficialFooter />
    </div>
  );
};
