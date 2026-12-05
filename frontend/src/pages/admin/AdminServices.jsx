import { useState } from "react";
import { api } from "../../services/api";
import { useLoad } from "../../components/useLoad";
import { Button, Card, ErrorNote, Field, Spinner, inputCls } from "../../components/ui";
import { PageTitle, Table, Td } from "../../components/admin";

const blank = { code: "", name_en: "", name_te: "", department: "", description_en: "", description_te: "", fee_amount: "0", source_url: "", fields: "", documents: "" };

// "key | English label | Telugu label | type" per line
const parseFields = (txt) => txt.split("\n").map((l) => l.trim()).filter(Boolean).map((l) => {
  const [key, label_en, label_te, type] = l.split("|").map((x) => x.trim());
  return { key, label_en, label_te: label_te || label_en, type: type || "text", required: true };
});

export default function AdminServices() {
  const { data, error, loading, reload } = useLoad(() => api.services());
  const [form, setForm] = useState(blank);
  const [open, setOpen] = useState(false);
  const [err, setErr] = useState(null);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  const run = async (fn) => { setErr(null); try { await fn(); reload(); } catch (e) { setErr(e); } };

  const create = (e) => { e.preventDefault(); run(async () => {
    await api.createService({ code: form.code, name_en: form.name_en, name_te: form.name_te, department: form.department,
      description_en: form.description_en, description_te: form.description_te, fee_amount: form.fee_amount || "0",
      source_url: form.source_url || null, required_fields: parseFields(form.fields),
      required_documents: form.documents.split("\n").map((x) => x.trim()).filter(Boolean) });
    setForm(blank); setOpen(false);
  }); };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between"><PageTitle>Services</PageTitle><Button onClick={() => setOpen(!open)}>{open ? "Close" : "Add service"}</Button></div>
      <ErrorNote error={err} />
      {open && (
        <Card><form onSubmit={create} className="grid md:grid-cols-2 gap-3">
          <Field label="Code (lowercase, underscores)"><input required className={inputCls} value={form.code} onChange={set("code")} /></Field>
          <Field label="Department"><input required className={inputCls} value={form.department} onChange={set("department")} /></Field>
          <Field label="Name (English)"><input required className={inputCls} value={form.name_en} onChange={set("name_en")} /></Field>
          <Field label="Name (Telugu)"><input required className={inputCls} value={form.name_te} onChange={set("name_te")} /></Field>
          <Field label="Description (English)"><textarea className={inputCls} value={form.description_en} onChange={set("description_en")} /></Field>
          <Field label="Description (Telugu)"><textarea className={inputCls} value={form.description_te} onChange={set("description_te")} /></Field>
          <Field label="Fee (INR)"><input type="number" min="0" step="0.01" className={inputCls} value={form.fee_amount} onChange={set("fee_amount")} /></Field>
          <Field label="Official source URL"><input className={inputCls} value={form.source_url} onChange={set("source_url")} /></Field>
          <Field label="Fields, one per line: key | English label | Telugu label | text, date or number" className="md:col-span-2"><textarea rows={4} className={inputCls} value={form.fields} onChange={set("fields")} /></Field>
          <Field label="Required documents, one per line" className="md:col-span-2"><textarea rows={3} className={inputCls} value={form.documents} onChange={set("documents")} /></Field>
          <div className="md:col-span-2"><Button type="submit">Save service</Button></div>
        </form></Card>)}
      {loading && <Spinner />}
      <ErrorNote error={error} onRetry={reload} />
      {data && (
        <Table head={["Code", "Name", "Department", "Fee", "Data status", ""]}>
          {data.map((s) => (
            <tr key={s.id}>
              <Td>{s.code}</Td><Td>{s.name_en}<br /><span className="text-ink/70">{s.name_te}</span></Td><Td>{s.department}</Td>
              <Td><input aria-label={`Fee for ${s.code}`} defaultValue={s.fee_amount} className={`${inputCls} w-24`} type="number" min="0" step="0.01"
                onBlur={(e) => e.target.value !== s.fee_amount && run(() => api.updateService(s.code, { fee_amount: e.target.value }))} /></Td>
              <Td>
                <select aria-label={`Status for ${s.code}`} className={inputCls} value={s.verification_status} onChange={(e) => run(() => api.updateService(s.code, { verification_status: e.target.value }))}>
                  {["unverified", "sample_data", "verified"].map((v) => <option key={v}>{v}</option>)}
                </select></Td>
              <Td><Button variant="quiet" onClick={() => run(() => api.deactivateService(s.code))}>Deactivate</Button></Td>
            </tr>))}
        </Table>)}
    </div>
  );
}
