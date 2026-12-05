import { Link } from "react-router-dom";
import { api } from "../../services/api";
import { useAuth } from "../../context/AuthContext";
import { useI18n } from "../../context/I18nContext";
import { useLoad } from "../../components/useLoad";
import { Card, ErrorNote, Spinner, fmtDate } from "../../components/ui";

export default function Dashboard() {
  const { user } = useAuth();
  const { t, lang } = useI18n();
  const { data, error, loading, reload } = useLoad(async () => {
    const [apps, appts, drafts] = await Promise.all([api.applications(), api.appointments(), api.drafts()]);
    return { apps, appts, drafts };
  });
  const upcoming = data?.appts.filter((a) => a.status === "booked").sort((a, b) => a.slot_start.localeCompare(b.slot_start))[0];
  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-2xl font-semibold">{t("welcome")}, {user.full_name}</h1>
        <p className="text-ink/80 mt-1 max-w-prose">{t("welcomeSub")}</p>
      </header>
      <div className="flex flex-wrap gap-3">
        <Link to="/ask" className="min-h-11 inline-flex items-center px-4 rounded-md bg-river text-white font-semibold hover:bg-river-dark">{t("askNow")}</Link>
        <Link to="/services" className="min-h-11 inline-flex items-center px-4 rounded-md border border-river text-river font-semibold hover:bg-river-soft">{t("browse")}</Link>
      </div>
      <p className="bg-sand-bg text-sand-text border border-sand-line rounded-md p-3 max-w-prose text-sm">{t("sandboxNote")}</p>
      {loading && <Spinner />}
      <ErrorNote error={error} onRetry={reload} />
      {data && (
        <div className="grid sm:grid-cols-2 gap-4">
          <Card>
            <h2 className="font-semibold mb-2">{t("myApps")}</h2>
            {data.apps.length === 0 && data.drafts.length === 0 && <p className="text-ink/70">{t("noApps")}</p>}
            {data.drafts.map((d) => <p key={d.id} className="text-sm py-1">{t("continueApplication")}: {d.status}</p>)}
            {data.apps.slice(0, 3).map((a) => (
              <p key={a.id} className="py-1"><span className="font-semibold">{a.reference_number}</span> <span className="text-ink/70">({a.status})</span></p>))}
            <Link to="/applications" className="text-river font-semibold underline text-sm">{t("applications")}</Link>
          </Card>
          <Card>
            <h2 className="font-semibold mb-2">{t("appointments")}</h2>
            {upcoming ? <p>{upcoming.booking_reference}<br /><span className="text-ink/70">{fmtDate(upcoming.slot_start, lang)}</span></p> : <p className="text-ink/70">{t("noAppointments")}</p>}
            <Link to="/appointments" className="text-river font-semibold underline text-sm">{t("appointments")}</Link>
          </Card>
        </div>
      )}
    </div>
  );
}
