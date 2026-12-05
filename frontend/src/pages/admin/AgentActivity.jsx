import { api } from "../../services/api";
import { useLoad } from "../../components/useLoad";
import { EmptyState, ErrorNote, Spinner, fmtDate } from "../../components/ui";
import { PageTitle, Table, Td } from "../../components/admin";

export default function AgentActivity() {
  const { data, error, loading, reload } = useLoad(() => api.adminAgentActivity());
  return (
    <div className="space-y-4">
      <PageTitle>Agent activity</PageTitle>
      {loading && <Spinner />}
      <ErrorNote error={error} onRetry={reload} />
      {data && (
        <>
          <Table head={["Agent", "Success", "Refused", "Error"]}>
            {Object.entries(data.agents).sort().map(([agent, o]) => <tr key={agent}><Td>{agent}</Td><Td>{o.success || 0}</Td><Td>{o.refused || 0}</Td><Td>{o.error || 0}</Td></tr>)}
          </Table>
          <h2 className="font-semibold">Recent refusals</h2>
          {data.recent_refusals.length === 0 && <EmptyState>No refusals recorded.</EmptyState>}
          {data.recent_refusals.length > 0 && (
            <Table head={["When", "Agent", "Action", "Details"]}>
              {data.recent_refusals.map((r) => <tr key={r.id}><Td>{fmtDate(r.created_at)}</Td><Td>{r.agent || "-"}</Td><Td>{r.action}</Td><Td className="font-mono text-xs break-all">{JSON.stringify(r.details)}</Td></tr>)}
            </Table>)}
        </>)}
    </div>
  );
}
