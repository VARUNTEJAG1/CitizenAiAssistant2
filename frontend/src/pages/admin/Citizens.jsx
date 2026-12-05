import { api } from "../../services/api";
import { useLoad } from "../../components/useLoad";
import { Button, EmptyState, ErrorNote, Spinner, fmtDate } from "../../components/ui";
import { PageTitle, Table, Td } from "../../components/admin";

export default function Citizens() {
  const { data, error, loading, reload } = useLoad(() => api.adminUsers({ role: "citizen", limit: 200 }));
  return (
    <div>
      <PageTitle>Citizens</PageTitle>
      {loading && <Spinner />}
      <ErrorNote error={error} onRetry={reload} />
      {data && data.length === 0 && <EmptyState>No citizens have registered yet.</EmptyState>}
      {data && data.length > 0 && (
        <Table head={["Name", "Email", "Phone", "Language", "Verified", "Status", ""]}>
          {data.map((u) => (
            <tr key={u.id}>
              <Td>{u.full_name}</Td><Td>{u.email || "-"}</Td><Td>{u.phone || "-"}</Td><Td>{u.preferred_language}</Td>
              <Td>{u.is_verified ? "Yes" : "No"}</Td><Td>{u.is_active ? "Active" : "Deactivated"}</Td>
              <Td><Button variant={u.is_active ? "danger" : "secondary"} onClick={async () => { await api.adminSetUserActive(u.id, !u.is_active); reload(); }}>{u.is_active ? "Deactivate" : "Reactivate"}</Button></Td>
            </tr>))}
        </Table>)}
    </div>
  );
}
