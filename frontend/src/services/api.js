// Every call goes to the real FastAPI backend. Set VITE_API_URL when the API is on another origin.
const BASE = import.meta.env.VITE_API_URL || "";
const TOKEN_KEY = "ca_token";

export const getToken = () => localStorage.getItem(TOKEN_KEY);
export const setToken = (t) => (t ? localStorage.setItem(TOKEN_KEY, t) : localStorage.removeItem(TOKEN_KEY));

export class ApiError extends Error {
  constructor(status, message, body) { super(message); this.status = status; this.body = body; }
}

async function request(path, { method = "GET", body, form, raw } = {}) {
  const headers = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  let payload;
  if (form) payload = form;
  else if (body !== undefined) { headers["Content-Type"] = "application/json"; payload = JSON.stringify(body); }
  let res;
  try { res = await fetch(`${BASE}${path}`, { method, headers, body: payload }); }
  catch { throw new ApiError(0, "Cannot reach the server. Check your connection and try again."); }
  if (raw) return res;
  const text = await res.text();
  let data = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  if (!res.ok) {
    const detail = typeof data === "object" && data ? data.detail : null;
    const msg = typeof detail === "string" ? detail : Array.isArray(detail) ? detail.map((d) => d.msg).join(", ") : `Request failed (${res.status})`;
    if (res.status === 401 && token) { setToken(null); window.dispatchEvent(new Event("ca-auth-expired")); }
    throw new ApiError(res.status, msg, data);
  }
  return data;
}

const q = (params) => { const s = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== undefined && v !== "" && v !== null)); return s.toString() ? `?${s}` : ""; };

export const api = {
  // auth
  register: (b) => request("/api/auth/register", { method: "POST", body: b }),
  login: (identifier, password) => request("/api/auth/login", { method: "POST", body: { identifier, password } }),
  changePassword: (current_password, new_password) => request("/api/auth/change-password", { method: "POST", body: { current_password, new_password } }),
  me: () => request("/api/auth/me"),
  updateMe: (b) => request("/api/auth/me", { method: "PATCH", body: b }),
  // citizen
  getProfile: () => request("/api/citizen/profile"),
  putProfile: (b) => request("/api/citizen/profile", { method: "PUT", body: b }),
  // services
  services: (params = {}) => request(`/api/services${q(params)}`),
  service: (code) => request(`/api/services/${code}`),
  createService: (b) => request("/api/services", { method: "POST", body: b }),
  updateService: (code, b) => request(`/api/services/${code}`, { method: "PUT", body: b }),
  deactivateService: (code) => request(`/api/services/${code}`, { method: "DELETE" }),
  // applications
  createDraft: (service_code, language) => request("/api/applications/drafts", { method: "POST", body: { service_code, language } }),
  drafts: () => request("/api/applications/drafts"),
  draft: (id) => request(`/api/applications/drafts/${id}`),
  updateDraft: (id, collected_data) => request(`/api/applications/drafts/${id}`, { method: "PATCH", body: { collected_data } }),
  abandonDraft: (id) => request(`/api/applications/drafts/${id}`, { method: "DELETE" }),
  reviewDraft: (id) => request(`/api/applications/drafts/${id}/review`, { method: "POST" }),
  confirmSubmit: (id, review_hash) => request(`/api/applications/drafts/${id}/confirm-submit`, { method: "POST", body: { review_hash } }),
  applications: () => request("/api/applications"),
  application: (id) => request(`/api/applications/${id}`),
  trackApplication: (reference) => request(`/api/applications/track/${encodeURIComponent(reference)}`),
  // documents
  documents: () => request("/api/documents"),
  uploadDocument: (file, doc_type, draft_id) => {
    const form = new FormData();
    form.append("file", file);
    if (doc_type) form.append("doc_type", doc_type);
    if (draft_id) form.append("draft_id", draft_id);
    return request("/api/documents", { method: "POST", form });
  },
  deleteDocument: (id) => request(`/api/documents/${id}`, { method: "DELETE" }),
  processDocument: (id) => request(`/api/documents/${id}/process`, { method: "POST" }),
  // appointments
  appointments: () => request("/api/appointments"),
  slots: (service_code, days = 14) => request(`/api/appointments/slots${q({ service_code, days })}`),
  bookAppointment: (b) => request("/api/appointments", { method: "POST", body: b }),
  cancelAppointment: (id) => request(`/api/appointments/${id}/cancel`, { method: "POST" }),
  rescheduleAppointment: (id, slot_start) => request(`/api/appointments/${id}/reschedule`, { method: "POST", body: { slot_start } }),
  // payments
  payments: () => request("/api/payments"),
  paymentQuote: (application_id) => request(`/api/payments/quote${q({ application_id })}`),
  startPayment: (application_id, quote_token) => request("/api/payments", { method: "POST", body: { application_id, quote_token } }),
  sandboxCheckout: (id, outcome) => request(`/api/payments/${id}/sandbox-checkout`, { method: "POST", body: { outcome } }),
  verifyPayment: (id, gateway_payment_id, signature) => request(`/api/payments/${id}/verify`, { method: "POST", body: { gateway_payment_id, signature } }),
  receipt: (id) => request(`/api/payments/${id}/receipt`),
  // notifications
  notifications: () => request("/api/notifications"),
  markRead: (id) => request(`/api/notifications/${id}/read`, { method: "POST" }),
  // chat and speech
  chat: (message, conversation_id) => request("/api/chat", { method: "POST", body: { message, conversation_id } }),
  chatHistory: (conversationId) => request(`/api/chat/${conversationId}/messages`),
  rag: (query, service_code) => request("/api/rag/query", { method: "POST", body: { query, service_code } }),
  transcribe: (blob, filename, language) => {
    const form = new FormData();
    form.append("file", blob, filename);
    form.append("filename", filename);
    if (language) form.append("language", language);
    return request("/api/speech/transcribe", { method: "POST", form });
  },
  synthesize: (text, language) => request("/api/speech/synthesize", { method: "POST", body: { text, language }, raw: true }),
  // admin
  adminUsers: (params = {}) => request(`/api/admin/users${q(params)}`),
  adminResetPassword: (id, new_password) => request(`/api/admin/users/${id}/reset-password`, { method: "POST", body: { new_password } }),
  adminSetUserActive: (id, is_active) => request(`/api/admin/users/${id}`, { method: "PATCH", body: { is_active } }),
  adminApplications: (params = {}) => request(`/api/admin/applications${q(params)}`),
  adminSetStatus: (id, status, note) => request(`/api/admin/applications/${id}/status`, { method: "PATCH", body: { status, note } }),
  adminAuditLogs: (params = {}) => request(`/api/admin/audit-logs${q(params)}`),
  adminKnowledge: () => request("/api/admin/knowledge-documents"),
  adminUploadKnowledge: (form) => request("/api/admin/knowledge-documents", { method: "POST", form }),
  adminVerifyKnowledge: (id, verification_status) => request(`/api/admin/knowledge-documents/${id}/verification`, { method: "PATCH", body: { verification_status } }),
  adminDeleteKnowledge: (id) => request(`/api/admin/knowledge-documents/${id}`, { method: "DELETE" }),
  adminIntegrations: () => request("/api/admin/integrations"),
  adminAgentActivity: () => request("/api/admin/agent-activity"),
};
