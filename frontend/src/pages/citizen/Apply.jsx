import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../../services/api";
import { useI18n } from "../../context/I18nContext";
import { Button, Card, ErrorNote, Field, ModeBadge, Spinner, inputCls } from "../../components/ui";

export default function Apply() {
  const { code } = useParams();
  const { t, lang } = useI18n();
  const [svc, setSvc] = useState(null);
  const [draft, setDraft] = useState(null);
  const [values, setValues] = useState({});
  const [docs, setDocs] = useState([]);
  const [review, setReview] = useState(null);
  const [missing, setMissing] = useState(null);
  const [done, setDone] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  async function load() {
    setError(null);
    try {
      const s = await api.service(code);
      const d = await api.createDraft(code, lang);
      setSvc(s); setDraft(d); setValues(d.collected_data);
      setDocs((await api.documents()).filter((x) => x.draft_id === d.id));
    } catch (e) { setError(e); }
  }
  useEffect(() => { load(); }, [code]); // eslint-disable-line

  const wrap = (fn) => async (...a) => { setBusy(true); setError(null); try { await fn(...a); } catch (e) { setError(e); } finally { setBusy(false); } };

  const save = wrap(async () => {
    const answered = Object.fromEntries(Object.entries(values).filter(([, v]) => String(v ?? "").trim()));
    const d = await api.updateDraft(draft.id, answered);
    setDraft(d); setValues(d.collected_data); setReview(null);
  });
  const upload = wrap(async (docType, file) => {
    if (!file) return;
    await api.uploadDocument(file, docType, draft.id);
    setDocs((await api.documents()).filter((x) => x.draft_id === draft.id)); setReview(null);
  });
  const startReview = wrap(async () => {
    setMissing(null);
    try { setReview(await api.reviewDraft(draft.id)); }
    catch (e) { if (e.status === 409 && e.body?.missing_fields) setMissing(e.body); else throw e; }
  });
  const confirm = wrap(async () => setDone(await api.confirmSubmit(draft.id, review.review_hash)));

  if (!svc) return error ? <ErrorNote error={error} onRetry={load} /> : <Spinner />;
  if (done) return (
    <Card className="max-w-xl space-y-2">
      <h1 className="text-2xl font-semibold">{t("submitted")}</h1>
      <p>{t("reference")}: <strong>{done.reference_number}</strong></p>
      <p className="flex items-center gap-2"><ModeBadge mode={done.integration_mode} /> <span className="text-sm">{t("submittedSim")}</span></p>
      <Link to="/applications" className="text-river font-semibold underline">{t("applications")}</Link>
    </Card>
  );

  const name = lang === "te" ? svc.name_te : svc.name_en;
  const docFor = (type) => docs.find((d) => (d.doc_type || "").toLowerCase() === type.toLowerCase());

  if (review) return (
    <div className="max-w-xl space-y-4">
      <h1 className="text-2xl font-semibold">{t("reviewTitle")}</h1>
      <Card>
        <h2 className="font-semibold mb-2">{name}</h2>
        <dl className="divide-y divide-line">
          {review.fields.map((f) => (
            <div key={f.key} className="py-2 grid grid-cols-3 gap-2"><dt className="text-ink/70 col-span-1">{lang === "te" ? f.label_te : f.label_en}</dt><dd className="col-span-2 font-semibold break-words">{f.value}</dd></div>))}
        </dl>
        {review.missing_documents?.length > 0 && <p className="text-sm mt-3 text-sand-text bg-sand-bg border border-sand-line rounded p-2">{t("docsLater")}: {review.missing_documents.join(", ")}</p>}
        <p className="text-sm mt-3">{t("fee")}: {Number(review.fee_amount) > 0 ? `${review.fee_amount} ${review.fee_currency}` : t("free")}</p>
        {review.verification_status !== "verified" && <p className="text-xs bg-sand-bg text-sand-text border border-sand-line rounded p-2 mt-2">Sample service data. Not yet verified by an administrator.</p>}
      </Card>
      <p className="text-sm text-ink/80">{t("confirmNote")}</p>
      <ErrorNote error={error} />
      <div className="flex gap-2">
        <Button onClick={confirm} disabled={busy}>{t("confirmSubmit")}</Button>
        <Button variant="secondary" onClick={() => setReview(null)}>{t("back")}</Button>
      </div>
    </div>
  );

  return (
    <div className="max-w-xl space-y-4">
      <h1 className="text-2xl font-semibold">{name}</h1>
      <Card className="space-y-3">
        {svc.required_fields.map((f) => (
          <Field key={f.key} label={`${lang === "te" ? f.label_te : f.label_en}${f.required ? "" : ""}`}
            hint={f.type === "date" ? "DD/MM/YYYY" : f.type === "number" ? t("amount") : undefined}>
            <input className={inputCls} value={values[f.key] ?? ""} onChange={(e) => setValues({ ...values, [f.key]: e.target.value })}
              inputMode={f.type === "number" ? "numeric" : undefined} />
          </Field>
        ))}
        <Button onClick={save} disabled={busy}>{t("saveAnswers")}</Button>
      </Card>
      {svc.required_documents.length > 0 && (
        <Card className="space-y-3">
          <h2 className="font-semibold">{t("yourDocuments")}</h2>
          {svc.required_documents.map((type) => {
            const have = docFor(type);
            return (
              <div key={type} className="flex flex-wrap items-center justify-between gap-2">
                <span>{type} {have && <span className="text-leaf font-semibold">- {have.filename}</span>}</span>
                <label className="cursor-pointer min-h-11 inline-flex items-center px-3 rounded-md border border-river text-river font-semibold hover:bg-river-soft">
                  {t("chooseFile")}
                  <input type="file" className="sr-only" accept=".pdf,.png,.jpg,.jpeg,.docx" onChange={(e) => upload(type, e.target.files[0])} />
                </label>
              </div>);
          })}
        </Card>
      )}
      <ErrorNote error={error} />
      {missing && (
        <div role="alert" className="border border-brick rounded-md p-3 text-sm">
          <p className="font-semibold">{t("incomplete")}</p>
          {missing.missing_fields.length > 0 && <p>{t("missingFields")}: {missing.missing_fields.join(", ")}</p>}
          {missing.missing_documents.length > 0 && <p>{t("missingDocs")}: {missing.missing_documents.join(", ")}</p>}
        </div>)}
      <Button onClick={startReview} disabled={busy}>{t("reviewApplication")}</Button>
    </div>
  );
}
