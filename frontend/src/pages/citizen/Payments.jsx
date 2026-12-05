import { useState } from "react";
import { api } from "../../services/api";
import { useI18n } from "../../context/I18nContext";
import { useLoad } from "../../components/useLoad";
import { Button, Card, EmptyState, ErrorNote, ModeBadge, Spinner, fmtDate } from "../../components/ui";

export default function Payments() {
  const { t, lang } = useI18n();
  const apps = useLoad(() => api.applications());
  const pays = useLoad(() => api.payments());
  const [quote, setQuote] = useState(null);
  const [pending, setPending] = useState(null); // payment waiting at the sandbox checkout
  const [receipt, setReceipt] = useState(null);
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  const run = async (fn) => { setBusy(true); setErr(null); try { await fn(); } catch (e) { setErr(e); } finally { setBusy(false); } };
  const paidApps = new Set(pays.data?.filter((p) => p.status === "success").map((p) => p.application_id));

  const review = (a) => run(async () => { setReceipt(null); setQuote(await api.paymentQuote(a.id)); });
  const confirm = () => run(async () => { setPending(await api.startPayment(quote.application_id, quote.quote_token)); setQuote(null); pays.reload(); });
  const finish = (outcome) => run(async () => {
    const cb = await api.sandboxCheckout(pending.id, outcome); // SANDBOX_SIMULATED gateway page
    const p = await api.verifyPayment(pending.id, cb.payment_id, cb.signature);
    setPending(null); pays.reload();
    if (p.status === "success") setReceipt(await api.receipt(p.id));
  });
  const showReceipt = (p) => run(async () => setReceipt(await api.receipt(p.id)));

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">{t("payments")}</h1>
      <p className="bg-sand-bg text-sand-text border border-sand-line rounded-md p-3 text-sm max-w-prose">Test mode. No real money moves and you never enter card details here.</p>
      <ErrorNote error={err} />

      {quote && (
        <Card className="max-w-md space-y-2">
          <h2 className="font-semibold">{t("reviewFee")}</h2>
          <p>{t("reference")}: {quote.reference_number}</p>
          <p className="text-xl font-semibold">{quote.amount} {quote.currency}</p>
          <div className="flex gap-2"><Button onClick={confirm} disabled={busy}>{t("confirmPay")}</Button><Button variant="secondary" onClick={() => setQuote(null)}>{t("cancel")}</Button></div>
        </Card>)}

      {pending && (
        <Card className="max-w-md space-y-2 border-sand-line">
          <h2 className="font-semibold flex items-center gap-2">{t("sandboxCheckout")} <ModeBadge mode="SANDBOX_SIMULATED" /></h2>
          <p className="text-sm">{pending.amount} {pending.currency}</p>
          <div className="flex gap-2"><Button onClick={() => finish("success")} disabled={busy}>{t("payOk")}</Button><Button variant="danger" onClick={() => finish("failure")} disabled={busy}>{t("payFail")}</Button></div>
        </Card>)}

      {receipt && (
        <Card className="max-w-md space-y-1">
          <h2 className="font-semibold">{t("receipt")} {receipt.receipt_number}</h2>
          <p>{receipt.amount} {receipt.currency}</p>
          <p className="text-sm text-ink/70">{fmtDate(receipt.paid_at, lang)} - {receipt.application_reference}</p>
          {receipt.notice && <p className="text-sm text-sand-text">{receipt.notice}</p>}
          <Button variant="quiet" onClick={() => setReceipt(null)}>{t("back")}</Button>
        </Card>)}

      <h2 className="font-semibold">{t("applications")}</h2>
      {apps.loading && <Spinner />}
      <ErrorNote error={apps.error} onRetry={apps.reload} />
      {apps.data && apps.data.length === 0 && <EmptyState>{t("noApps")}</EmptyState>}
      <div className="space-y-2">
        {apps.data?.map((a) => (
          <Card key={a.id} className="flex flex-wrap items-center justify-between gap-2">
            <span>{a.reference_number} <span className="text-sm text-ink/70">({a.status})</span></span>
            {paidApps.has(a.id) ? <span className="text-leaf font-semibold">{t("receipt")}</span> : <Button variant="secondary" onClick={() => review(a)} disabled={busy}>{t("payFee")}</Button>}
          </Card>))}
      </div>

      <h2 className="font-semibold">{t("payments")}</h2>
      {pays.data && pays.data.length === 0 && <EmptyState>{t("noPayments")}</EmptyState>}
      <div className="space-y-2">
        {pays.data?.map((p) => (
          <Card key={p.id} className="flex flex-wrap items-center justify-between gap-2">
            <div><p className="font-semibold">{p.amount} {p.currency} - {p.status}</p><p className="text-sm text-ink/70">{fmtDate(p.created_at, lang)} <ModeBadge mode={p.integration_mode} /></p></div>
            {p.status === "success" && <Button variant="secondary" onClick={() => showReceipt(p)}>{t("viewReceipt")}</Button>}
          </Card>))}
      </div>
    </div>
  );
}
