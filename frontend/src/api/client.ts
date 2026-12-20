const TOKEN_KEY = "pramaanuw_session_token";

export const getToken = (): string | null => {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
};

export const setToken = (tok: string | null) => {
  try {
    if (tok) localStorage.setItem(TOKEN_KEY, tok);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    /* ignore */
  }
};

export async function apiFetch<T = any>(path: string, init?: RequestInit): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {};
  if (!(init?.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  const res = await fetch(path, {
    ...init,
    headers: { ...headers, ...((init?.headers as Record<string, string>) || {}) },
  });
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      msg = data.detail || msg;
    } catch {
      /* ignore */
    }
    throw new Error(msg);
  }
  return res.json();
}

export async function downloadProtectedFile(path: string, filename: string): Promise<void> {
  const token = getToken();
  const res = await fetch(path, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!res.ok) {
    let msg = `Download failed (${res.status})`;
    try {
      const data = await res.json();
      msg = data.detail || msg;
    } catch {
      /* ignore */
    }
    throw new Error(msg);
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export const API = {
  // Auth
  login: (email: string, password: string) =>
    apiFetch("/api/auth/login", { method: "POST", body: JSON.stringify({ email, password }) }),
  register: (body: { full_name: string; email: string; phone: string; password: string }) =>
    apiFetch("/api/auth/register", { method: "POST", body: JSON.stringify(body) }),
  me: () => apiFetch("/api/auth/me"),
  logout: () => apiFetch("/api/auth/logout", { method: "POST" }),

  // Live Free Public Indian APIs
  lookupPin: (pin: string) => apiFetch(`/api/public/pincode/${encodeURIComponent(pin)}`),
  lookupIfsc: (ifsc: string) => apiFetch(`/api/public/ifsc/${encodeURIComponent(ifsc)}`),

  // Core
  overview: () => apiFetch("/api/overview"),
  presets: () => apiFetch("/api/presets"),
  sampleDocs: () => apiFetch("/api/sample-docs"),
  uploadDoc: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return apiFetch("/api/documents/upload", { method: "POST", body: fd });
  },
  attachSampleDoc: (filename: string) =>
    apiFetch(`/api/documents/attach-sample/${encodeURIComponent(filename)}`, { method: "POST" }),
  underwrite: (payload: any) =>
    apiFetch("/api/underwrite", { method: "POST", body: JSON.stringify(payload) }),
  listApps: (params?: { outcome?: string; product_type?: string; segment?: string; search?: string }) => {
    const q = new URLSearchParams();
    if (params?.outcome && params.outcome !== "ALL") q.set("outcome", params.outcome);
    if (params?.product_type && params.product_type !== "ALL") q.set("product_type", params.product_type);
    if (params?.segment && params.segment !== "ALL") q.set("segment", params.segment);
    if (params?.search) q.set("search", params.search);
    const qs = q.toString();
    return apiFetch(`/api/applications${qs ? `?${qs}` : ""}`);
  },
  getApp: (appRef: string) => apiFetch(`/api/applications/${encodeURIComponent(appRef)}`),
  reviewApp: (appRef: string, body: any) =>
    apiFetch(`/api/applications/${encodeURIComponent(appRef)}/review`, { method: "POST", body: JSON.stringify(body) }),
  revokeConsent: (appRef: string, consentId: number) =>
    apiFetch(`/api/applications/${encodeURIComponent(appRef)}/consents/${consentId}/revoke`, { method: "POST" }),
  simulatePath: (appRef: string, patch: Record<string, number>) =>
    apiFetch(`/api/applications/${encodeURIComponent(appRef)}/simulate-path`, {
      method: "POST",
      body: JSON.stringify({ patch }),
    }),
  repaymentAnalysis: (appRef: string) =>
    apiFetch(`/api/applications/${encodeURIComponent(appRef)}/repayment-analysis`),

  // Policy & Maker-Checker
  listPolicies: () => apiFetch("/api/policies"),
  simulatePolicy: (config: any) =>
    apiFetch("/api/policies/simulate", { method: "POST", body: JSON.stringify(config) }),
  publishPolicy: (body: any) =>
    apiFetch("/api/policies/publish", { method: "POST", body: JSON.stringify(body) }),
  listProposals: () => apiFetch("/api/policies/proposals"),
  createProposal: (body: any) =>
    apiFetch("/api/policies/proposals", { method: "POST", body: JSON.stringify(body) }),
  decideProposal: (ref: string, decision: "APPROVE" | "REJECT", remarks: string) =>
    apiFetch(`/api/policies/proposals/${encodeURIComponent(ref)}/decide`, {
      method: "POST",
      body: JSON.stringify({ decision, remarks }),
    }),

  // Governance
  auditEvents: (limit = 100) => apiFetch(`/api/audit/events?limit=${limit}`),
  verifyAudit: () => apiFetch("/api/audit/verify"),
  modelMetrics: () => apiFetch("/api/models/metrics"),
  getRuntimeToggles: () => apiFetch("/api/runtime/toggles"),
  setRuntimeToggles: (body: any) =>
    apiFetch("/api/runtime/toggles", { method: "POST", body: JSON.stringify(body) }),
  resetDemoData: () => apiFetch("/api/admin/reset-demo", { method: "POST" }),
};
