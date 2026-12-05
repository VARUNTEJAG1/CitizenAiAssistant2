import { render, screen, cleanup, waitFor, fireEvent } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { I18nProvider } from "../context/I18nContext";
import { AuthProvider } from "../context/AuthContext";

const citizen = { id: "u1", full_name: "Ravi Kumar", email: "r@example.com", phone: null, role: "citizen", preferred_language: "en", is_verified: true, is_active: true };
const admin = { ...citizen, id: "a1", full_name: "Platform Admin", role: "admin" };
const service = { id: "s1", code: "income_certificate", name_en: "Income Certificate", name_te: "ఆదాయ ధృవీకరణ పత్రం", department: "Revenue Department",
  description_en: "Certificate", description_te: "ధృవీకరణ", required_fields: [{ key: "applicant_name", label_en: "Applicant full name", label_te: "దరఖాస్తుదారు పూర్తి పేరు", type: "text", required: true }],
  required_documents: ["Proof of identity"], fee_amount: "0.00", fee_currency: "INR", verification_status: "sample_data", is_active: true };
const draft = { id: "d1", service_id: "s1", status: "collecting", language: "en", collected_data: {}, missing_fields: ["applicant_name"] };

function mockApi(user) {
  const routes = {
    "/api/auth/me": user, "/api/services": [service], "/api/services/income_certificate": service,
    "/api/applications/drafts": [draft], "/api/admin/integrations": [{ name: "PostgreSQL", mode: "REAL", status: "up", detail: "" }, { name: "Payment gateway", mode: "SANDBOX_SIMULATED", status: "simulated", detail: "" }],
    "/api/admin/agent-activity": { agents: { safety: { success: 3, refused: 1 } }, recent_refusals: [] },
  };
  global.fetch = vi.fn(async (url, opts = {}) => {
    const path = String(url).split("?")[0];
    let body = routes[path] ?? [];
    if (path === "/api/applications/drafts" && opts.method === "POST") body = draft;
    return { ok: true, status: 200, text: async () => JSON.stringify(body), json: async () => body };
  });
}

function mount(path, user) {
  localStorage.setItem("ca_token", "t");
  mockApi(user);
  return render(
    <MemoryRouter initialEntries={[path]}><I18nProvider><AuthProvider><App /></AuthProvider></I18nProvider></MemoryRouter>
  );
}

beforeEach(() => { localStorage.clear(); window.HTMLElement.prototype.scrollIntoView = () => {}; });
afterEach(cleanup);

describe("signed out", () => {
  it("shows the login form with a language switch", async () => {
    mockApi(citizen);
    render(<MemoryRouter><I18nProvider><AuthProvider><App /></AuthProvider></I18nProvider></MemoryRouter>);
    expect(await screen.findByText("Password")).toBeTruthy();
    expect(screen.queryByText(/code/i)).toBeNull();  // no one-time code anywhere
    fireEvent.click(screen.getByText("తెలుగు"));
    expect(await screen.findByText("పాస్‌వర్డ్")).toBeTruthy();
  });
});

describe("citizen portal", () => {
  const pages = [
    ["/", "Hello, Ravi Kumar"], ["/ask", "Ask"], ["/services", "Income Certificate"], ["/apply/income_certificate", "Applicant full name"],
    ["/applications", "You have no applications yet."], ["/documents", "Nothing here yet."], ["/appointments", "You have no appointments."],
    ["/payments", "No payments yet."], ["/notifications", "No notifications."],
  ];
  for (const [path, text] of pages) {
    it(`renders ${path}`, async () => {
      mount(path, citizen);
      await waitFor(() => expect(screen.getAllByText(new RegExp(text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"))).length).toBeGreaterThan(0), { timeout: 3000 });
    });
  }
  it("switches the whole interface to Telugu", async () => {
    mount("/", citizen);
    await screen.findByText("Hello, Ravi Kumar");
    fireEvent.click(screen.getAllByText("తెలుగు")[0]);
    expect(await screen.findByText("నమస్కారం, Ravi Kumar")).toBeTruthy();
    expect(screen.getAllByText("సేవలు").length).toBeGreaterThan(0);
  });
  it("never shows admin screens to a citizen", async () => {
    mount("/admin", citizen);
    await screen.findByText("Hello, Ravi Kumar");
    expect(screen.queryByText("Admin console")).toBeNull();
  });
});

describe("admin portal", () => {
  const pages = [["/admin", "What is live and what is simulated"], ["/admin/citizens", "No citizens have registered yet."], ["/admin/services", "Income Certificate"],
    ["/admin/knowledge", "Uploaded documents start as unverified"], ["/admin/applications", "No applications match."], ["/admin/agents", "Recent refusals"],
    ["/admin/audit", "No entries match."], ["/admin/integrations", "Payment gateway"]];
  for (const [path, text] of pages) {
    it(`renders ${path}`, async () => {
      mount(path, admin);
      await waitFor(() => expect(screen.getAllByText(new RegExp(text)).length).toBeGreaterThan(0), { timeout: 3000 });
    });
  }
  it("labels live versus simulated integrations", async () => {
    mount("/admin/integrations", admin);
    await screen.findByText("Payment gateway");
    expect(screen.getAllByText("Simulated").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Live").length).toBeGreaterThan(0);
  });
});
