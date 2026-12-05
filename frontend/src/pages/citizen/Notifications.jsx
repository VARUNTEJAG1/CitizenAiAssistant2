import { api } from "../../services/api";
import { useI18n } from "../../context/I18nContext";
import { useLoad } from "../../components/useLoad";
import { Button, Card, EmptyState, ErrorNote, ModeBadge, Spinner, fmtDate } from "../../components/ui";

export default function Notifications() {
  const { t, lang } = useI18n();
  const { data, error, loading, reload } = useLoad(() => api.notifications());
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">{t("notifications")}</h1>
      {loading && <Spinner />}
      <ErrorNote error={error} onRetry={reload} />
      {data && data.length === 0 && <EmptyState>{t("noNotes")}</EmptyState>}
      <div className="space-y-2">
        {data?.map((n) => (
          <Card key={n.id} className={n.is_read ? "opacity-70" : "border-river"}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-semibold">{n.title}</p>
              <span className="text-xs flex items-center gap-2">{n.channel} <ModeBadge mode={n.integration_mode} />{n.delivery_status === "failed" && <span className="text-brick font-semibold">not delivered</span>}</span>
            </div>
            <p>{n.body}</p>
            <div className="flex items-center justify-between">
              <span className="text-xs text-ink/70">{fmtDate(n.created_at, lang)}</span>
              {!n.is_read && <Button variant="quiet" onClick={async () => { await api.markRead(n.id); reload(); }}>{t("markRead")}</Button>}
            </div>
          </Card>))}
      </div>
    </div>
  );
}
