import { useState } from "react";
import { api } from "../../services/api";
import { useLoad } from "../../components/useLoad";
import { Button, Card, EmptyState, ErrorNote, Field, Spinner, inputCls } from "../../components/ui";
import { PageTitle, Table, Td } from "../../components/admin";

export default function Knowledge() {
  const docs = useLoad(() => api.adminKnowledge());
  const svcs = useLoad(() => api.services());
  const [form, setForm] = useState({ title: "", department: "", service_code: "", source_url: "", publication_date: "", language: "en" });
  const [file, setFile] = useState(null);
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  const run = async (fn) => { setErr(null); try { await fn(); docs.reload(); } catch (e) { setErr(e); } };

  const upload = (e) => { e.preventDefault(); setBusy(true); run(async () => {
    const fd = new FormData();
    fd.append("file", file);
    Object.entries(form).forEach(([k, v]) => v && fd.append(k, v));
    await api.adminUploadKnowledge(fd);
    setFile(null); e.target.reset();
  }).finally(() => setBusy(false)); };

  return (
    <div className="space-y-4">
      <PageTitle>Knowledge base</PageTitle>
      <p className="text-sm text-ink/80 max-w-prose">Uploaded documents start as unverified and are not used to answer citizens until you mark them verified.</p>
      <Card>
        <form onSubmit={upload} className="grid md:grid-cols-2 gap-3">
          <Field label="Title"><input required className={inputCls} value={form.title} onChange={set("title")} /></Field>
          <Field label="Department"><input required className={inputCls} value={form.department} onChange={set("department")} /></Field>
          <Field label="Service">
            <select className={inputCls} value={form.service_code} onChange={set("service_code")}>
              <option value="">Not tied to one service</option>
              {svcs.data?.map((s) => <option key={s.code} value={s.code}>{s.name_en}</option>)}
            </select></Field>
          <Field label="Language"><select className={inputCls} value={form.language} onChange={set("language")}><option value="en">English</option><option value="te">Telugu</option></select></Field>
          <Field label="Official source URL"><input className={inputCls} value={form.source_url} onChange={set("source_url")} /></Field>
          <Field label="Publication date"><input type="date" className={inputCls} value={form.publication_date} onChange={set("publication_date")} /></Field>
          <Field label="File (PDF, DOCX or TXT)" className="md:col-span-2"><input required type="file" accept=".pdf,.docx,.txt" onChange={(e) => setFile(e.target.files[0])} /></Field>
          <div className="md:col-span-2"><Button type="submit" disabled={busy || !file}>{busy ? "Reading and indexing..." : "Upload and index"}</Button></div>
        </form>
      </Card>
      <ErrorNote error={err} />
      {docs.loading && <Spinner />}
      <ErrorNote error={docs.error} onRetry={docs.reload} />
      {docs.data && docs.data.length === 0 && <EmptyState>No documents yet.</EmptyState>}
      {docs.data && docs.data.length > 0 && (
        <Table head={["Title", "Department", "Service", "Language", "Chunks", "Verification", ""]}>
          {docs.data.map((d) => (
            <tr key={d.id}>
              <Td>{d.title}</Td><Td>{d.department}</Td><Td>{d.service_code || "-"}</Td><Td>{d.language}</Td><Td>{d.chunk_count}</Td>
              <Td><select aria-label={`Verification for ${d.title}`} className={inputCls} value={d.verification_status} onChange={(e) => run(() => api.adminVerifyKnowledge(d.id, e.target.value))}>
                {["unverified", "verified", "rejected"].map((v) => <option key={v}>{v}</option>)}</select></Td>
              <Td><Button variant="quiet" onClick={() => run(() => api.adminDeleteKnowledge(d.id))}>Delete</Button></Td>
            </tr>))}
        </Table>)}
    </div>
  );
}
