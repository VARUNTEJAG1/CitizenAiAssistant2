# Agentic AI Citizen Assistant: Architecture (Step 0)

## 1. System architecture

```mermaid
flowchart LR
  subgraph Channels
    W[Web app - React] ; WA[WhatsApp webhook] ; IV[IVR webhook]
  end
  W --> API
  WA --> API
  IV --> API
  subgraph Backend [FastAPI]
    API[Routers + RBAC + audit] --> SVC[Services]
    API --> ORCH[LangGraph orchestrator]
    ORCH --> SUP[Supervisor] --> SAFE[Safety and Validation]
    SAFE --> RAGA[RAG Retrieval] --> GOV[Government Info]
    SAFE --> DOC[Document Processing]
    SAFE --> APP[Application Filling]
    SAFE --> APPT[Appointment Booking]
    SAFE --> PAY[Payment]
    SAFE --> TRK[Tracking]
    SAFE --> NOTI[Notification]
  end
  SVC --> PG[(PostgreSQL)]
  RAGA --> CH[(ChromaDB)]
  APP --> AD[Adapters: gov portal, appointments, payments, WhatsApp, IVR - SANDBOX_SIMULATED]
  ORCH --> LLM[Gemini via provider interface]
```

Every branch passes through the Safety agent. Submission and payment nodes use LangGraph interrupts, so they cannot run without an explicit confirmation message from the citizen.

## 2. ER schema

Tables: users, otp_codes, citizen_profiles, government_services, knowledge_documents, documents, application_drafts, applications, application_events, appointments, payments, notifications, audit_logs, chat_messages. `application_events` gives the tracking agent a real milestone history and `chat_messages` holds the visible conversation. LangGraph adds its own checkpoint tables in the same database.

```mermaid
erDiagram
  users ||--o{ otp_codes : has
  users ||--o| citizen_profiles : has
  users ||--o{ application_drafts : starts
  users ||--o{ applications : owns
  users ||--o{ documents : uploads
  users ||--o{ appointments : books
  users ||--o{ payments : makes
  users ||--o{ notifications : receives
  users ||--o{ knowledge_documents : uploads
  government_services ||--o{ application_drafts : for
  government_services ||--o{ applications : for
  government_services ||--o{ appointments : for
  application_drafts ||--o{ documents : attaches
  application_drafts }o--o| applications : becomes
  applications ||--o{ application_events : timeline
  applications ||--o{ documents : has
  applications ||--o{ appointments : has
  applications ||--o{ payments : has
```

`audit_logs` has no foreign keys on purpose, so rows survive user deletion. A database trigger rejects UPDATE and DELETE on it. `payments` stores only gateway order and payment ids, never card data.

## 3. API inventory (50 paths, generated from the running app; live docs at /docs)

**admin**

- `GET /api/admin/agent-activity`
- `GET /api/admin/applications`
- `PATCH /api/admin/applications/{app_id}/status`
- `GET /api/admin/audit-logs`
- `GET /api/admin/integrations`
- `GET, POST /api/admin/knowledge-documents`
- `DELETE /api/admin/knowledge-documents/{doc_id}`
- `PATCH /api/admin/knowledge-documents/{doc_id}/verification`
- `GET /api/admin/users`
- `PATCH /api/admin/users/{user_id}`
- `POST /api/admin/users/{user_id}/reset-password`

**applications**

- `GET /api/applications`
- `GET, POST /api/applications/drafts`
- `GET, PATCH, DELETE /api/applications/drafts/{draft_id}`
- `POST /api/applications/drafts/{draft_id}/confirm-submit`
- `POST /api/applications/drafts/{draft_id}/review`
- `GET /api/applications/track/{reference}`
- `GET /api/applications/{app_id}`

**appointments**

- `GET, POST /api/appointments`
- `GET /api/appointments/slots`
- `POST /api/appointments/{appt_id}/cancel`
- `POST /api/appointments/{appt_id}/reschedule`

**auth**

- `POST /api/auth/change-password`
- `POST /api/auth/login`
- `GET, PATCH /api/auth/me`
- `POST /api/auth/register`
- `POST /api/auth/request-otp`
- `POST /api/auth/verify-otp`

**chat**

- `POST /api/chat`
- `GET /api/chat/{conversation_id}/messages`

**citizen**

- `GET, PUT /api/citizen/profile`

**documents**

- `GET, POST /api/documents`
- `GET, DELETE /api/documents/{doc_id}`
- `POST /api/documents/{doc_id}/process`

**health**

- `GET /api/health`

**notifications**

- `GET /api/notifications`
- `POST /api/notifications/{notification_id}/read`

**payments**

- `GET, POST /api/payments`
- `GET /api/payments/quote`
- `GET /api/payments/{pay_id}/receipt`
- `POST /api/payments/{pay_id}/sandbox-checkout`
- `POST /api/payments/{pay_id}/verify`

**rag**

- `POST /api/rag/query`

**services**

- `GET, POST /api/services`
- `GET, PUT, DELETE /api/services/{code}`

**speech**

- `POST /api/speech/synthesize`
- `POST /api/speech/transcribe`

**tracking**

- `GET /api/tracking/{reference}`

**webhooks**

- `POST /api/webhooks/ivr`
- `POST /api/webhooks/whatsapp`

## 4. Folder structure

```
backend/app/core        config, security (JWT, password hashing, OTP hashing), db, logging, llm provider
backend/app/models      SQLAlchemy models        backend/alembic   migrations 0001 to 0004
backend/app/schemas     Pydantic schemas         backend/app/services   business logic and refusal gates
backend/app/api/routes  FastAPI routers          backend/app/adapters   sandbox adapters (labelled SANDBOX_SIMULATED)
backend/app/rag         loaders, chunking, embeddings, Chroma store, retriever, cited answers
backend/app/agents      LangGraph state, graph, supervisor, safety, agents, confirmation checkpoint
backend/tests           130 pytest tests         sample_docs/   invented sample documents
frontend/src            React + Tailwind app     docs/          this file
```

## 5. Known deviations from the prompts

- LangChain is not used. Chunking, embedding calls and ChromaDB are used directly.
- The payment gateway is an in-house sandbox modelled on Razorpay test mode. A real Razorpay or Stripe test-mode client is not built.
- WhatsApp and IVR webhooks accept a simple signed JSON format, not the Meta or Twilio payload formats.
- Gemini, Whisper and gTTS code paths are written but were not run against the live services.
- Sign-in is email or phone plus password. The one-time-code mode still exists (AUTH_MODE=otp) but delivery is simulated.
