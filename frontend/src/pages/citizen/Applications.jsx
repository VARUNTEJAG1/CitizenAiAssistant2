import { useState } from "react";
import { api } from "../../services/api";
import { useI18n } from "../../context/I18nContext";
import { useLoad } from "../../components/useLoad";
import { Button, Card, EmptyState, ErrorNote, Field, ModeBadge, Spinner, fmtDate, inputCls } from "../../components/ui";

export default function Applications() {
  const { t, lang } = useI18n();
  const { data, error, loading, reload } = useLoad(() => api.applications());
  const [detail, setDetail] = useState(null);
  const [ref, setRef] = useState("");
  const [err2, setErr2] = useState(null);

  const open = async (loader) => { setErr2(null); try { setDetail(await loader()); } catch (e) { setErr2(e); } };
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">{t("applications")}</h1>
      <form onSubmit={(e) => { e.preventDefault(); ref.trim() && open(() => api.trackApplication(ref.trim())); }} className="flex flex-wrap items-end gap-2 max-w-lg">
        <Field label={t("trackBy")} className="flex-1 min-w-48"><input className={inputCls} value={ref} onChange={(e) => setRef(e.target.value)} placeholder="SBX-..." /></Field>
        <Button type="submit">{t("track")}</Button>
      </form>
      <ErrorNote error={err2} />
      {detail && (
        <Card className="space-y-2">
          <div className="flex flex-wrap items-center gap-2"><h2 className="font-semibold text-lg">{detail.reference_number}</h2><ModeBadge mode={detail.integration_mode} /></div>
          <p>{t("status")}: <strong>{detail.status}</strong></p>
          <h3 className="font-semibold">{t("history")}</h3>
          <ol className="border-l-2 border-river pl-4 space-y-2">
            {detail.events.map((e, i) => (
              <li key={i}><p className="font-semibold">{e.status}</p>{e.note && <p className="text-sm">{e.note}</p>}<p className="text-xs text-ink/70">{fmtDate(e.created_at, lang)}</p></li>))}
          </ol>
          <Button variant="quiet" onClick={() => setDetail(null)}>{t("back")}</Button>
        </Card>)}
      {loading && <Spinner />}
      <ErrorNote error={error} onRetry={reload} />
      {data && data.length === 0 && <EmptyState>{t("noApps")}</EmptyState>}
      <div className="space-y-2">
        {data?.map((a) => (
          <Card key={a.id} className="flex flex-wrap items-center justify-between gap-2">
            <div><p className="font-semibold">{a.reference_number}</p><p className="text-sm text-ink/70">{t("status")}: {a.status} - {fmtDate(a.submitted_at || a.created_at, lang)}</p></div>
            <Button variant="secondary" onClick={() => open(() => api.application(a.id))}>{t("track")}</Button>
          </Card>))}
      </div>
    </div>
  );
}
