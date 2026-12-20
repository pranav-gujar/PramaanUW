import React, { useEffect, useState } from "react";
import { API, getToken, setToken } from "./api/client";
import { Layout, RouteKey } from "./components/Layout";
import { AuthPage, AuthUser } from "./pages/AuthPage";
import { OverviewPage } from "./pages/OverviewPage";
import { ApplyPage } from "./pages/ApplyPage";
import { ApplicationsPage } from "./pages/ApplicationsPage";
import { ApplicationDetailPage } from "./pages/ApplicationDetailPage";
import { PolicyStudioPage } from "./pages/PolicyStudioPage";
import { AuditPage } from "./pages/AuditPage";
import { ModelsPage } from "./pages/ModelsPage";

export default function App() {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [booting, setBooting] = useState(true);
  const [route, setRoute] = useState<RouteKey>("overview");
  const [selectedRef, setSelectedRef] = useState<string>("");
  const [meta, setMeta] = useState<{ referCount: number; pendingProposals: number; auditValid: boolean }>({
    referCount: 0,
    pendingProposals: 0,
    auditValid: true,
  });

  useEffect(() => {
    const tok = getToken();
    if (!tok) {
      setBooting(false);
      return;
    }
    API.me()
      .then((res) => {
        setUser(res.user);
        setRoute(res.user.role === "borrower" ? "applications" : "overview");
      })
      .catch(() => setToken(null))
      .finally(() => setBooting(false));
  }, []);

  const refreshMeta = () => {
    if (!user) return;
    API.overview()
      .then((d) =>
        setMeta({
          referCount: d.kpis.refer_count,
          pendingProposals: d.pending_proposals_count || 0,
          auditValid: d.audit_integrity.valid,
        })
      )
      .catch(() => {});
  };

  useEffect(() => {
    if (user) refreshMeta();
  }, [user, route]);

  const handleAuthenticated = (u: AuthUser) => {
    setUser(u);
    setRoute(u.role === "borrower" ? "applications" : "overview");
  };

  const handleLogout = async () => {
    try {
      await API.logout();
    } catch {
      /* ignore */
    }
    setToken(null);
    setUser(null);
    setSelectedRef("");
  };

  if (booting) {
    return (
      <div className="min-h-screen bg-[#F9FAFB] flex items-center justify-center text-xs text-slate-500">
        Loading PramaanUW…
      </div>
    );
  }

  if (!user) {
    return <AuthPage onAuthenticated={handleAuthenticated} />;
  }

  const openApp = (appRef: string) => {
    setSelectedRef(appRef);
    setRoute("detail");
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const isStaff = user.role === "officer" || user.role === "admin";
  const isAdmin = user.role === "admin";

  return (
    <Layout
      user={user}
      onLogout={handleLogout}
      active={route}
      onNavigate={(r) => {
        setRoute(r);
        window.scrollTo({ top: 0, behavior: "smooth" });
      }}
      referCount={meta.referCount}
      pendingProposals={meta.pendingProposals}
      auditValid={meta.auditValid}
    >
      {route === "overview" && isStaff && <OverviewPage onNavigate={setRoute} onOpenApp={openApp} />}
      {route === "apply" && (
        <ApplyPage
          user={user}
          onCompleted={(ref) => {
            refreshMeta();
            openApp(ref);
          }}
        />
      )}
      {route === "applications" && <ApplicationsPage mode="all" onOpenApp={openApp} />}
      {route === "refer" && isStaff && <ApplicationsPage mode="refer" onOpenApp={openApp} />}
      {route === "detail" && selectedRef && (
        <ApplicationDetailPage
          appRef={selectedRef}
          user={user}
          onOpenApp={openApp}
          onBack={() => {
            refreshMeta();
            setRoute("applications");
          }}
        />
      )}
      {route === "policy" && isStaff && <PolicyStudioPage user={user} onPublished={refreshMeta} onOpenApp={openApp} />}
      {route === "audit" && isAdmin && <AuditPage onOpenApp={openApp} />}
      {route === "models" && isAdmin && <ModelsPage onReset={refreshMeta} />}
    </Layout>
  );
}
