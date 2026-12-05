import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { useI18n } from "../context/I18nContext";
import { api } from "../services/api";
import { useEffect, useState } from "react";

const link = ({ isActive }) =>
  `block px-3 py-2 rounded-md font-semibold ${isActive ? "bg-river text-white" : "text-ink hover:bg-river-soft"}`;

function LangSwitch() {
  const { lang, setLang, t } = useI18n();
  return (
    <div role="group" aria-label={t("language")} className="flex border border-line rounded-md overflow-hidden bg-white">
      {[["en", "English"], ["te", "తెలుగు"]].map(([code, name]) => (
        <button key={code} onClick={() => setLang(code)} aria-pressed={lang === code}
          className={`px-3 min-h-10 text-sm font-semibold ${lang === code ? "bg-river text-white" : "text-ink hover:bg-river-soft"}`}>{name}</button>
      ))}
    </div>
  );
}

export function CitizenLayout() {
  const { user, logout } = useAuth();
  const { t } = useI18n();
  const [unread, setUnread] = useState(0);
  useEffect(() => { api.notifications().then((n) => setUnread(n.filter((x) => !x.is_read).length)).catch(() => {}); }, []);
  const nav = [["/", t("home"), true], ["/ask", t("ask")], ["/services", t("services")], ["/applications", t("applications")],
    ["/documents", t("documents")], ["/appointments", t("appointments")], ["/payments", t("payments")], ["/notifications", unread ? `${t("notifications")} (${unread})` : t("notifications")]];
  return (
    <div className="min-h-screen md:flex">
      <aside className="md:w-60 md:min-h-screen bg-white border-b md:border-b-0 md:border-r border-line p-3">
        <div className="flex items-center justify-between md:block">
          <p className="text-lg font-semibold text-river-dark px-3 py-2">{t("appName")}</p>
          <div className="md:mt-2 md:px-3"><LangSwitch /></div>
        </div>
        <nav aria-label="Main" className="mt-2 flex md:block gap-1 overflow-x-auto md:overflow-visible pb-1">
          {nav.map(([to, label, end]) => <NavLink key={to} to={to} end={end} className={link}><span className="whitespace-nowrap">{label}</span></NavLink>)}
        </nav>
        <div className="hidden md:block mt-6 px-3 text-sm text-ink/70">
          <p className="truncate">{user.full_name}</p>
          <button onClick={logout} className="text-river font-semibold underline mt-1">{t("signOut")}</button>
        </div>
        <button onClick={logout} className="md:hidden text-river font-semibold underline px-3 mt-2">{t("signOut")}</button>
      </aside>
      <main className="flex-1 p-4 md:p-8 max-w-5xl w-full"><Outlet /></main>
    </div>
  );
}

const ADMIN_NAV = [["/admin", "Overview", true], ["/admin/citizens", "Citizens"], ["/admin/services", "Services"], ["/admin/knowledge", "Knowledge base"],
  ["/admin/applications", "Applications"], ["/admin/agents", "Agent activity"], ["/admin/audit", "Audit log"], ["/admin/integrations", "Integrations"]];

export function AdminLayout() {
  const { user, logout } = useAuth();
  return (
    <div className="min-h-screen md:flex">
      <aside className="md:w-56 md:min-h-screen bg-ink text-white p-3">
        <p className="text-lg font-semibold px-3 py-2">Admin console</p>
        <nav aria-label="Admin" className="flex md:block gap-1 overflow-x-auto">
          {ADMIN_NAV.map(([to, label, end]) => (
            <NavLink key={to} to={to} end={end}
              className={({ isActive }) => `block px-3 py-2 rounded-md font-semibold whitespace-nowrap ${isActive ? "bg-white text-ink" : "text-white hover:bg-white/10"}`}>{label}</NavLink>
          ))}
        </nav>
        <div className="mt-6 px-3 text-sm text-white/80">
          <p className="truncate">{user.full_name}</p>
          <button onClick={logout} className="underline font-semibold mt-1">Sign out</button>
        </div>
      </aside>
      <main className="flex-1 p-4 md:p-8 w-full overflow-x-auto"><Outlet /></main>
    </div>
  );
}
