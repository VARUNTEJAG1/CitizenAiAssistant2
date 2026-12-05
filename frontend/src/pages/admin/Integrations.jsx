import { api } from "../../services/api";
import { useLoad } from "../../components/useLoad";
import { ErrorNote, ModeBadge, Spinner } from "../../components/ui";
import { PageTitle, Table, Td } from "../../components/admin";

export default function Integrations() {
  const { data, error, loading, reload } = useLoad(() => api.adminIntegrations());
  return (
    <div className="space-y-4">
      <PageTitle>Integrations</PageTitle>
      <p className="text-sm text-ink/80 max-w-prose">Live means a real system or our own storage. Simulated means behaviour is imitated for testing. Local fallback is a real computation that is not the production provider.</p>
      {loading && <Spinner />}
      <ErrorNote error={error} onRetry={reload} />
      {data && <Table head={["Integration", "Mode", "Status", "Detail"]}>{data.map((i) => <tr key={i.name}><Td>{i.name}</Td><Td><ModeBadge mode={i.mode} /></Td><Td>{i.status}</Td><Td>{i.detail}</Td></tr>)}</Table>}
    </div>
  );
}
