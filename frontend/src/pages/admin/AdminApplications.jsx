import { useState } from "react";
import { api } from "../../services/api";
import { useLoad } from "../../components/useLoad";
import { Button, EmptyState, ErrorNote, ModeBadge, Spinner, fmtDate, inputCls } from "../../components/ui";
import { PageTitle, Table, Td } from "../../components/admin";

const STATUSES = ["under_review", "documents_required", "approved", "rejected"];

export default function AdminApplications() {
  const [filter, setFilter] = useState("");
  const { data, error, loading, reload } = useLoad(() => api.adminApplications({ status: filter, limit: 200 }), [filter]);
  const [pick, setPick] = useState({});
  const [err, setErr] = useState(null);
  const apply = async (a) => { setErr(null); try { await api.adminSetStatus(a.id, pick[a.id] || STATUSES[0]); reload(); } catch (e) { setErr(e); } };
  return (
    <div className="space-y-4">
      <PageTitle>Applications</PageTitle>
      <select aria-label="Filter by status" className={`${inputCls} max-w-xs`} value={filter} onChange={(e) => setFilter(e.target.value)}>
        <option value="">All statuses</option>{["submitted", ...STATUSES].map((s) => <option key={s}>{s}</option>)}
      </select>
      <p className="text-sm text-ink/80 max-w-prose">Changing a status stands in for the department officer. It adds a timeline entry and notifies the citizen.</p>
      <ErrorNote error={err} />
      {loading && <Spinner />}
      <ErrorNote error={error} onRetry={reload} />
      {data && data.length === 0 && <EmptyState>No applications match.</EmptyState>}
      {data && data.length > 0 && (
        <Table head={["Reference", "Status", "Submitted", "Mode", "Change status"]}>
          {data.map((a) => (
            <tr key={a.id}>
              <Td>{a.reference_number}</Td><Td>{a.status}</Td><Td>{a.submitted_at ? fmtDate(a.submitted_at) : "-"}</Td><Td><ModeBadge mode={a.integration_mode} /></Td>
              <Td><div className="flex gap-2">
                <select aria-label={`New status for ${a.reference_number}`} className={inputCls} value={pick[a.id] || STATUSES[0]} onChange={(e) => setPick({ ...pick, [a.id]: e.target.value })}>{STATUSES.map((s) => <option key={s}>{s}</option>)}</select>
                <Button variant="secondary" onClick={() => apply(a)}>Apply</Button></div></Td>
            </tr>))}
        </Table>)}
    </div>
  );
}
