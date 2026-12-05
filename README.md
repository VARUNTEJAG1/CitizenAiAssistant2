# Agentic AI Citizen Assistant

English and Telugu government-services assistant: web chat with voice, WhatsApp and IVR (sandbox), RAG with citations,
guided applications with a confirmation step, appointments, test-mode payments, tracking, admin portal, audit log.

## Run it on your computer (needs Python 3.12, Node 20+, PostgreSQL 16)

1. Create the database (Linux/macOS; on Windows use pgAdmin with the same names):
   psql -U postgres -c "CREATE USER citizen WITH PASSWORD 'citizen' SUPERUSER;"
   psql -U postgres -c "CREATE DATABASE citizen_assistant OWNER citizen;"
   psql -U postgres -c "CREATE DATABASE citizen_assistant_test OWNER citizen;"

2. Backend:
   cd backend
   python -m venv .venv && source .venv/bin/activate        (Windows: .venv\Scripts\activate)
   pip install -r requirements.txt
   cp .env.example .env                                     (then set JWT_SECRET to any long random text)
   alembic upgrade head
   python -m app.seed
   python -m app.rag.ingest_samples
   uvicorn app.main:app --reload --port 8000
   API docs: http://localhost:8000/docs

3. Frontend (new terminal):
   cd frontend
   npm install
   npm run dev
   Open http://localhost:5173

4. Sign in with email or phone plus a password (no one-time codes).
   Citizen: choose "Create account", pick a password of 8+ characters, and you are signed in.
   Admin: email admin@example.gov and the SEED_ADMIN_PASSWORD from backend/.env
   (if it was empty, `python -m app.seed` printed a generated password once).
   Forgot password: an administrator resets it under the Citizens page, or via POST /api/admin/users/{id}/reset-password.

## Tests
   cd backend && pytest                      (130 tests, needs the citizen_assistant_test database)
   cd frontend && npm test && npm run build  (21 render tests, production build)
   cd frontend && API_URL=http://localhost:8000 npm run check:api   (needs the backend running)

## Deploy as one service (API and web app together)
   The Dockerfile builds the web app and serves it from the API, so there is one service, one URL and no CORS setup.

   Docker on any machine:
      JWT_SECRET=some-long-random-text SEED_ADMIN_PASSWORD=pick-a-password docker compose up --build
      open http://localhost:8000

   Render (free plans work for a demo):
      1. Put this folder in a GitHub repository.
      2. Render dashboard > New > Blueprint > choose the repository.
      3. When asked, type a value for SEED_ADMIN_PASSWORD (the admin password). Everything else is filled in by render.yaml.
      4. Apply. When the build finishes, the service URL is your live link.
      5. Sign in as admin@example.gov with the password you typed. Citizens use "Create account".
   Free plans have no persistent disk: uploaded files vanish on restart, and the sample documents are reloaded at startup.
   Free services also sleep when idle, so the first page load can take about a minute. Check Render's current free-plan limits.

## Optional settings (backend/.env)
   GEMINI_API_KEY + EMBEDDING_PROVIDER=gemini + LLM_PROVIDER=gemini   Gemini answers and embeddings (re-run ingest_samples after switching)
   ASR_PROVIDER=gemini|whisper, TTS_PROVIDER=gtts                      server speech (otherwise the web app types and uses browser speech)
   WEBHOOK_SECRET                                                      enables /api/webhooks/whatsapp and /api/webhooks/ivr (HMAC-SHA256 in X-Signature)

## Honest limits
   Simulated (labelled SANDBOX_SIMULATED in the app): OTP delivery, government portal, appointment calendar, payment gateway,
   WhatsApp and IVR/SMS delivery. Sample services and documents are invented test data, not official rules.
   Not tested against live services: Gemini, Whisper, gTTS. The UI was build- and render-tested, not clicked through in a browser.
   Sign-in is email or phone plus password. The email or phone is not proven to belong to the person (no code is sent),
   so treat it as a demo-grade sign-up. Real email or SMS verification needs a provider that is not connected.
   AUTO_LOAD_SAMPLES loads invented documents marked verified: use it for demos only, never for real citizens.
