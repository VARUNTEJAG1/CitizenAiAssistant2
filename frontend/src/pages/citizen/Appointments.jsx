import { useState } from "react";
import { api } from "../../services/api";
import { useI18n } from "../../context/I18nContext";
import { useLoad } from "../../components/useLoad";
import { Button, Card, EmptyState, ErrorNote, Field, ModeBadge, Spinner, fmtDate, inputCls } from "../../components/ui";

export default function Appointments() {
  const { t, lang } = useI18n();
  const list = useLoad(() => api.appointments());
  const svcs = useLoad(() => api.services());
  const [code, setCode] = useState("");
  const [slots, setSlots] = useState([]);
  const [slot, setSlot] = useState("");
  const [changing, setChanging] = useState(null); // appointment being rescheduled
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  const run = async (fn) => { setBusy(true); setErr(null); try { await fn(); } catch (e) { setErr(e); } finally { setBusy(false); } };

  const pickService = (c, forAppt = null) => run(async () => {
    setCode(c); setSlot(""); setChanging(forAppt);
    setSlots(c ? (await api.slots(c)).slots : []);
  });
  const confirm = () => run(async () => {
    if (changing) await api.rescheduleAppointment(changing.id, slot);
    else await api.bookAppointment({ service_code: code, slot_start: slot });
    setSlots([]); setSlot(""); setChanging(null); setCode(""); list.reload();
  });
  const codeOf = (serviceId) => svcs.data?.find((s) => s.id === serviceId)?.code;
  const nameOf = (serviceId) => { const s = svcs.data?.find((x) => x.id === serviceId); return s ? (lang === "te" ? s.name_te : s.name_en) : ""; };

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">{t("appointments")}</h1>
      <Card className="space-y-3 max-w-xl">
        <h2 className="font-semibold">{changing ? t("reschedule") : t("bookAppointment")}</h2>
        {!changing && (
          <Field label={t("service")}>
            <select className={inputCls} value={code} onChange={(e) => pickService(e.target.value)}>
              <option value="">-</option>
              {svcs.data?.map((s) => <option key={s.code} value={s.code}>{lang === "te" ? s.name_te : s.name_en}</option>)}
            </select>
          </Field>)}
        {slots.length > 0 && (
          <Field label={t("chooseSlot")}>
            <select className={inputCls} value={slot} onChange={(e) => setSlot(e.target.value)}>
              <option value="">-</option>
              {slots.map((s) => <option key={s} value={s}>{fmtDate(s, lang)}</option>)}
            </select>
          </Field>)}
        {code && slots.length === 0 && !busy && <p className="text-ink/70">No slots are available right now.</p>}
        <div className="flex gap-2">
          <Button disabled={!slot || busy} onClick={confirm}>{changing ? t("reschedule") : t("book")}</Button>
          {changing && <Button variant="secondary" onClick={() => { setChanging(null); setSlots([]); setCode(""); }}>{t("cancel")}</Button>}
        </div>
      </Card>
      <ErrorNote error={err} />
      {list.loading && <Spinner />}
      <ErrorNote error={list.error} onRetry={list.reload} />
      {list.data && list.data.length === 0 && <EmptyState>{t("noAppointments")}</EmptyState>}
      <div className="space-y-2">
        {list.data?.map((a) => (
          <Card key={a.id} className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <p className="font-semibold">{a.booking_reference} <ModeBadge mode={a.integration_mode} /></p>
              <p>{nameOf(a.service_id)}</p>
              <p className="text-sm text-ink/70">{fmtDate(a.slot_start, lang)} - {a.status}{a.location ? ` - ${a.location}` : ""}</p>
            </div>
            {a.status === "booked" && (
              <div className="flex gap-2">
                <Button variant="secondary" onClick={() => pickService(codeOf(a.service_id), a)}>{t("reschedule")}</Button>
                <Button variant="quiet" onClick={() => run(async () => { await api.cancelAppointment(a.id); list.reload(); })}>{t("cancelAppt")}</Button>
              </div>)}
          </Card>))}
      </div>
    </div>
  );
}
