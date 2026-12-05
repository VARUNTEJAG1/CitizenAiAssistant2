import { useState } from "react";
import { api } from "../../services/api";
import { useI18n } from "../../context/I18nContext";
import { useLoad } from "../../components/useLoad";
import { Button, Card, EmptyState, ErrorNote, Field, Spinner, fmtDate, inputCls } from "../../components/ui";

export default function Documents() {
  const { t, lang } = useI18n();
  const { data, error, loading, reload } = useLoad(() => api.documents());
  const [docType, setDocType] = useState("");
  const [err, setErr] = useState(null);
  const [result, setResult] = useState(null);
  const run = async (fn) => { setErr(null); try { await fn(); } catch (e) { setErr(e); } };

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">{t("documents")}</h1>
      <Card className="flex flex-wrap items-end gap-3 max-w-xl">
        <Field label={t("documentType")} className="flex-1 min-w-48"><input className={inputCls} value={docType} onChange={(e) => setDocType(e.target.value)} placeholder="Proof of identity" /></Field>
        <label className="cursor-pointer min-h-11 inline-flex items-center px-4 rounded-md bg-river text-white font-semibold hover:bg-river-dark">
          {t("upload")}
          <input type="file" className="sr-only" accept=".pdf,.png,.jpg,.jpeg,.docx"
            onChange={(e) => e.target.files[0] && run(async () => { await api.uploadDocument(e.target.files[0], docType); e.target.value = ""; reload(); })} />
        </label>
      </Card>
      <ErrorNote error={err} />
      {result && (
        <Card>
          <h2 className="font-semibold">{t("extracted")}</h2>
          {Object.keys(result.proposed_fields).length === 0 ? <p className="text-ink/70">{t("none")}</p> :
            <ul>{Object.entries(result.proposed_fields).map(([k, v]) => <li key={k}>{k}: <strong>{v}</strong></li>)}</ul>}
          {result.note === "ocr_unavailable" && <p className="text-sm text-brick">Text could not be read: OCR is not available on this server.</p>}
        </Card>)}
      {loading && <Spinner />}
      <ErrorNote error={error} onRetry={reload} />
      {data && data.length === 0 && <EmptyState>{t("nothingHere")}</EmptyState>}
      <div className="space-y-2">
        {data?.map((d) => (
          <Card key={d.id} className="flex flex-wrap items-center justify-between gap-2">
            <div><p className="font-semibold break-all">{d.filename}</p><p className="text-sm text-ink/70">{d.doc_type || "-"} - {d.validation_status} - {fmtDate(d.created_at, lang)}</p></div>
            <div className="flex gap-2">
              <Button variant="secondary" onClick={() => run(async () => { setResult(await api.processDocument(d.id)); reload(); })}>{t("readDocument")}</Button>
              <Button variant="quiet" onClick={() => run(async () => { await api.deleteDocument(d.id); reload(); })}>{t("delete")}</Button>
            </div>
          </Card>))}
      </div>
    </div>
  );
}
