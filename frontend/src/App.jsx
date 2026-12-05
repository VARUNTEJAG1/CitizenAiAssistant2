import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./context/AuthContext";
import { AdminLayout, CitizenLayout } from "./components/Layout";
import { Spinner } from "./components/ui";
import Login from "./pages/Login";
import Dashboard from "./pages/citizen/Dashboard";
import Chat from "./pages/citizen/Chat";
import Services from "./pages/citizen/Services";
import Apply from "./pages/citizen/Apply";
import Applications from "./pages/citizen/Applications";
import Documents from "./pages/citizen/Documents";
import Appointments from "./pages/citizen/Appointments";
import Payments from "./pages/citizen/Payments";
import Notifications from "./pages/citizen/Notifications";
import AdminHome from "./pages/admin/AdminHome";
import Citizens from "./pages/admin/Citizens";
import AdminServices from "./pages/admin/AdminServices";
import Knowledge from "./pages/admin/Knowledge";
import AdminApplications from "./pages/admin/AdminApplications";
import AgentActivity from "./pages/admin/AgentActivity";
import AuditLog from "./pages/admin/AuditLog";
import Integrations from "./pages/admin/Integrations";

export default function App() {
  const { user, ready } = useAuth();
  if (!ready) return <Spinner />;
  if (!user) return <Routes><Route path="*" element={<Login />} /></Routes>;
  if (user.role === "admin") {
    return (
      <Routes>
        <Route element={<AdminLayout />}>
          <Route path="/admin" element={<AdminHome />} />
          <Route path="/admin/citizens" element={<Citizens />} />
          <Route path="/admin/services" element={<AdminServices />} />
          <Route path="/admin/knowledge" element={<Knowledge />} />
          <Route path="/admin/applications" element={<AdminApplications />} />
          <Route path="/admin/agents" element={<AgentActivity />} />
          <Route path="/admin/audit" element={<AuditLog />} />
          <Route path="/admin/integrations" element={<Integrations />} />
        </Route>
        <Route path="*" element={<Navigate to="/admin" replace />} />
      </Routes>
    );
  }
  return (
    <Routes>
      <Route element={<CitizenLayout />}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/ask" element={<Chat />} />
        <Route path="/services" element={<Services />} />
        <Route path="/apply/:code" element={<Apply />} />
        <Route path="/applications" element={<Applications />} />
        <Route path="/documents" element={<Documents />} />
        <Route path="/appointments" element={<Appointments />} />
        <Route path="/payments" element={<Payments />} />
        <Route path="/notifications" element={<Notifications />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
