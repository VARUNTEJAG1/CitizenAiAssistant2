import { useState } from "react";
import { api } from "../../services/api";
import { useLoad } from "../../components/useLoad";
import { EmptyState, ErrorNote, Field, Spinner, fmtDate, inputCls } from "../../components/ui";
import { PageTitle, Table, Td } from "../../components/admin";

export default function AuditLog() {
  const [f, setF] = useState({ agent: "", outcome: "", action: "" });
  const { data, error, loading, reload } = useLoad(() => api.adminAuditLogs({ ...f, limit: 200 }), [f.agent, f.outcome, f.action]);
  return (
    <div className="space-y-4">
      <PageTitle>Audit log</PageTitle>
      <p className="text-sm text-ink/80">Entries cannot be edited or deleted. The database rejects both.</p>
      <div className="flex flex-wrap gap-3">
        <Field label="Agent"><input className={inputCls} value={f.agent} onChange={(e) => setF({ ...f, agent: e.target.value })} placeholder="safety" /></Field>
        <Field label="Action"><input className={inputCls} value={f.action} onChange={(e) => setF({ ...f, action: e.target.value })} placeholder="application_submitted" /></Field>
        <Field label="Outcome"><select className={inputCls} value={f.outcome} onChange={(e) => setF({ ...f, outcome: e.target.value })}><option value="">Any</option>{["success", "refused", "error"].map((o) => <option key={o}>{o}</option>)}</select></Field>
      </div>
      {loading && <Spinner />}
      <ErrorNote error={error} onRetry={reload} />
      {data && data.length === 0 && <EmptyState>No entries match.</EmptyState>}
      {data && data.length > 0 && (
        <Table head={["When", "Actor", "Agent", "Action", "Outcome", "Details"]}>
          {data.map((r) => <tr key={r.id}><Td>{fmtDate(r.created_at)}</Td><Td>{r.actor_type}</Td><Td>{r.agent || "-"}</Td><Td>{r.action}</Td>
            <Td className={r.outcome === "refused" ? "text-brick font-semibold" : ""}>{r.outcome}</Td><Td className="font-mono text-xs break-all max-w-md">{r.details ? JSON.stringify(r.details) : ""}</Td></tr>)}
        </Table>)}
    </div>
  );
}
