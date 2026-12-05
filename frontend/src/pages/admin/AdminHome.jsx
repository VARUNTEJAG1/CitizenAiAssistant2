import { api } from "../../services/api";
import { useLoad } from "../../components/useLoad";
import { Card, ErrorNote, ModeBadge, Spinner } from "../../components/ui";
import { PageTitle } from "../../components/admin";

export default function AdminHome() {
  const { data, error, loading, reload } = useLoad(async () => {
    const [users, apps, integ, activity] = await Promise.all([api.adminUsers({ role: "citizen", limit: 200 }), api.adminApplications({ limit: 200 }), api.adminIntegrations(), api.adminAgentActivity()]);
    return { users, apps, integ, activity };
  });
  return (
    <div>
      <PageTitle>Overview</PageTitle>
      {loading && <Spinner />}
      <ErrorNote error={error} onRetry={reload} />
      {data && (
        <div className="space-y-4">
          <div className="grid sm:grid-cols-3 gap-4">
            <Card><p className="text-3xl font-semibold">{data.users.length}</p><p className="text-ink/70">Citizens</p></Card>
            <Card><p className="text-3xl font-semibold">{data.apps.length}</p><p className="text-ink/70">Applications</p></Card>
            <Card><p className="text-3xl font-semibold">{data.activity.recent_refusals.length}</p><p className="text-ink/70">Recent safety refusals</p></Card>
          </div>
          <Card>
            <h2 className="font-semibold mb-2">What is live and what is simulated</h2>
            <ul className="grid sm:grid-cols-2 gap-x-6 gap-y-1">
              {data.integ.map((i) => <li key={i.name} className="flex items-center justify-between gap-2 py-1 border-b border-line"><span>{i.name}</span><ModeBadge mode={i.mode} /></li>)}
            </ul>
          </Card>
        </div>)}
    </div>
  );
}
