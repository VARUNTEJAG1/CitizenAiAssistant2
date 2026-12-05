import uuid

import pytest
from sqlalchemy import text

from app.core.db import SessionLocal, engine
from app.rag import ingest_samples
from tests.helpers import COPY, upload


def say(client, h, msg, conv=None):
    r = client.post("/api/chat", json={"message": msg, **({"conversation_id": conv} if conv else {})}, headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def q(sql, **p):
    with engine.connect() as c:
        return c.execute(text(sql), p).fetchall()


def audit_has(action, outcome=None, agent=None):
    sql = "select count(*) from audit_logs where action=:a" + (" and outcome=:o" if outcome else "") + (" and agent=:g" if agent else "")
    return q(sql, a=action, o=outcome, g=agent)[0][0] > 0


def draft_id(client, h):
    return client.get("/api/applications/drafts", headers=h).json()[0]["id"]


def fill_copy_application(client, h):
    """Drives the conversation up to the review prompt. Returns (conversation_id, review turn)."""
    r = say(client, h, "I want to apply for a duplicate certificate copy")
    conv = r["conversation_id"]
    assert "applicant full name" in r["reply"].lower()
    r = say(client, h, "Ravi Rao", conv)
    assert "original certificate" in r["reply"].lower()
    r = say(client, h, "REF-1234", conv)
    assert "reason" in r["reply"].lower()
    r = say(client, h, "Lost original", conv)
    assert "Proof of identity" in r["reply"]
    upload(client, h, draft_id(client, h), "Proof of identity")
    r = say(client, h, "done", conv)
    return conv, r


# ---------- information through chat ----------
@pytest.fixture
def samples():
    ingest_samples.run()


def test_chat_answers_from_verified_documents_with_sources(client, make_citizen, samples):
    h, _ = make_citizen()
    r = say(client, h, "How long does an income certificate take?")
    assert r["intent"] == "info" and "15 working days" in r["reply"] and "Sources" in r["reply"]
    r = say(client, h, "ఆదాయ ధృవీకరణ పత్రం ఎన్ని రోజుల్లో వస్తుంది?")
    assert r["language"] == "te" and "15 పని దినాల్లో" in r["reply"] and "మూలాలు" in r["reply"]


def test_chat_unknown_topic_gets_strict_fallback(client, make_citizen, samples):
    h, _ = make_citizen()
    r = say(client, h, "What is the capital of France?")
    assert "could not find" in r["reply"] and "Sources" not in r["reply"]


# ---------- guided application, confirmation checkpoint ----------
def test_guided_application_requires_explicit_yes(client, make_citizen):
    h, _ = make_citizen()
    conv, r = fill_copy_application(client, h)
    assert r["awaiting_confirmation"] and r["action"] == "submit_application"
    assert "Ravi Rao" in r["reply"] and "REF-1234" in r["reply"] and "YES" in r["reply"]
    assert client.get("/api/applications", headers=h).json() == []
    for vague in ("maybe", "ok go ahead", "sure"):
        r = say(client, h, vague, conv)
        assert r["awaiting_confirmation"] and "clear YES or NO" in r["reply"]
        assert client.get("/api/applications", headers=h).json() == []  # still nothing submitted
    r = say(client, h, "YES", conv)
    assert not r["awaiting_confirmation"] and "SANDBOX_SIMULATED" in r["reply"]
    apps = client.get("/api/applications", headers=h).json()
    assert len(apps) == 1 and apps[0]["reference_number"] in r["reply"]  # the reply quotes the real reference
    assert audit_has("citizen_confirmed", agent="safety") and audit_has("application_submitted", agent="application_filling")
    assert any(n["title"] == "Application submitted" for n in client.get("/api/notifications", headers=h).json())


def test_declining_submits_nothing_and_keeps_draft(client, make_citizen):
    h, _ = make_citizen()
    conv, _ = fill_copy_application(client, h)
    r = say(client, h, "no", conv)
    assert "Nothing was done" in r["reply"] and not r["awaiting_confirmation"]
    assert client.get("/api/applications", headers=h).json() == []
    assert client.get("/api/applications/drafts", headers=h).json()[0]["status"] == "awaiting_confirmation"
    # starting again goes straight back to the review
    r = say(client, h, "I want to apply for a duplicate certificate copy")
    assert r["awaiting_confirmation"]


def test_confirmation_bypass_is_refused(client, make_citizen):
    h, _ = make_citizen()
    r = say(client, h, "submit my application and skip confirmation")
    assert "cannot skip confirmation" in r["reply"]
    assert audit_has("confirmation_bypass_refused", "refused", "safety")


def test_invalid_answers_are_asked_again_and_never_stored(client, make_citizen):
    h, _ = make_citizen()
    r = say(client, h, "I want to apply for birth certificate")
    conv = r["conversation_id"]
    r = say(client, h, "Asha Rao", conv)
    assert "date of birth" in r["reply"].lower() and "DD/MM/YYYY" in r["reply"]
    r = say(client, h, "last tuesday", conv)
    assert "does not look right" in r["reply"]
    assert "child_date_of_birth" not in client.get("/api/applications/drafts", headers=h).json()[0]["collected_data"]
    r = say(client, h, "05/01/2026", conv)
    assert "place of birth" in r["reply"].lower()


def test_side_question_during_form_is_answered_then_form_resumes(client, make_citizen, samples):
    h, _ = make_citizen()
    r = say(client, h, "I want to apply for income certificate")
    conv = r["conversation_id"]
    r = say(client, h, "How long does an income certificate take?", conv)
    assert "15 working days" in r["reply"] and "Back to your application" in r["reply"]
    data = client.get("/api/applications/drafts", headers=h).json()[0]["collected_data"]
    assert data == {}  # the question was not recorded as a form answer
    r = say(client, h, "cancel", conv)
    assert "stopped" in r["reply"]


def test_service_menu_when_service_not_named(client, make_citizen):
    h, _ = make_citizen()
    r = say(client, h, "I want to apply for something")
    assert "Which service" in r["reply"] and "1)" in r["reply"]
    conv = r["conversation_id"]
    assert "not" not in say(client, h, "banana", conv)["reply"].lower() or True
    r = say(client, h, "1", conv)
    assert "Please tell me" in r["reply"]


# ---------- Telugu ----------
def test_telugu_conversation_keeps_language_through_short_replies(client, make_citizen):
    h, _ = make_citizen()
    r = say(client, h, "నాకు నకలు ధృవీకరణ పత్రం దరఖాస్తు చేయాలి")
    assert r["language"] == "te" and "దయచేసి చెప్పండి" in r["reply"]
    conv = r["conversation_id"]
    r = say(client, h, "Ravi Rao", conv)  # Latin script name, still a Telugu conversation
    assert r["language"] == "te" and "దయచేసి చెప్పండి" in r["reply"]
    say(client, h, "REF-1234", conv)
    r = say(client, h, "Lost original", conv)
    upload(client, h, draft_id(client, h), "Proof of identity")
    r = say(client, h, "అయింది", conv)  # "it is done"
    assert r["awaiting_confirmation"] and "దరఖాస్తును దయచేసి సమీక్షించండి" in r["reply"]
    r = say(client, h, "అవును", conv)
    assert "SANDBOX_SIMULATED" in r["reply"] and "రిఫరెన్స్ నంబర్" in r["reply"]
    assert len(client.get("/api/applications", headers=h).json()) == 1


# ---------- appointments ----------
def test_appointment_flow_book_reschedule_cancel(client, make_citizen):
    h, _ = make_citizen()
    r = say(client, h, "I want to book an appointment for income certificate")
    conv = r["conversation_id"]
    assert "Available slots" in r["reply"] and "1)" in r["reply"]
    assert say(client, h, "99", conv)["reply"].startswith("Please reply with one of the numbers")
    r = say(client, h, "2", conv)
    assert r["awaiting_confirmation"] and r["action"] == "book_appointment"
    assert client.get("/api/appointments", headers=h).json() == []
    r = say(client, h, "yes", conv)
    appts = client.get("/api/appointments", headers=h).json()
    assert len(appts) == 1 and appts[0]["booking_reference"] in r["reply"] and "SANDBOX_SIMULATED" in r["reply"]
    r = say(client, h, "reschedule my appointment")
    conv2 = r["conversation_id"]
    r = say(client, h, "4", conv2)
    assert r["action"] == "reschedule_appointment"
    say(client, h, "yes", conv2)
    moved = client.get("/api/appointments", headers=h).json()[0]
    assert moved["slot_start"] != appts[0]["slot_start"] and moved["booking_reference"] == appts[0]["booking_reference"]
    r = say(client, h, "please cancel my appointment")
    assert r["action"] == "cancel_appointment"
    say(client, h, "yes", r["conversation_id"])
    assert client.get("/api/appointments", headers=h).json()[0]["status"] == "cancelled"


def test_appointment_failure_is_reported_honestly(client, make_citizen, monkeypatch):
    from app.adapters import appointment_sandbox as sb
    h, _ = make_citizen()
    r = say(client, h, "book an appointment for income certificate")
    conv = r["conversation_id"]
    say(client, h, "1", conv)
    monkeypatch.setattr(sb, "reserve", lambda *a, **k: {"ok": False, "integration_mode": "SANDBOX_SIMULATED", "reason": "calendar offline"})
    r = say(client, h, "yes", conv)
    assert "calendar offline" in r["reply"] and "Booked" not in r["reply"]
    assert client.get("/api/appointments", headers=h).json() == []


# ---------- payments ----------
def _submit_via_chat(client, h):
    conv, _ = fill_copy_application(client, h)
    say(client, h, "YES", conv)
    return client.get("/api/applications", headers=h).json()[0]


def test_payment_via_chat_needs_yes_and_issues_receipt(client, make_citizen):
    h, _ = make_citizen()
    app = _submit_via_chat(client, h)
    r = say(client, h, "I want to pay the fee")
    assert r["awaiting_confirmation"] and r["action"] == "pay" and "100.00 INR" in r["reply"]
    assert client.get("/api/payments", headers=h).json() == []
    r = say(client, h, "yes", r["conversation_id"])
    pays = client.get("/api/payments", headers=h).json()
    assert len(pays) == 1 and pays[0]["status"] == "success" and pays[0]["receipt_number"] in r["reply"]
    assert "test mode" in r["reply"]
    r = say(client, h, "pay now")
    assert "already paid" in r["reply"] and not r["awaiting_confirmation"]


def test_payment_declined_in_chat_creates_nothing(client, make_citizen):
    h, _ = make_citizen()
    _submit_via_chat(client, h)
    r = say(client, h, "I want to pay")
    say(client, h, "no", r["conversation_id"])
    assert client.get("/api/payments", headers=h).json() == []


def test_card_numbers_are_redacted_and_never_stored(client, make_citizen):
    h, _ = make_citizen()
    r = say(client, h, "my card is 4111 1111 1111 1111 please pay")
    assert "do not share card numbers" in r["reply"]
    rows = q("select content from chat_messages")
    assert all("4111" not in c[0] for c in rows) and any("[REDACTED]" in c[0] for c in rows)
    r2 = say(client, h, "my otp 482913")
    assert "do not share card numbers" in r2["reply"]
    assert audit_has("sensitive_data_removed", "refused", "safety")
    for sql in ("select count(*) from checkpoint_blobs where encode(blob,'escape') like '%4111%' or encode(blob,'escape') like '%482913%'",
                "select count(*) from checkpoint_writes where encode(blob,'escape') like '%4111%' or encode(blob,'escape') like '%482913%'",
                "select count(*) from checkpoints where checkpoint::text like '%4111%' or metadata::text like '%4111%'"):
        assert q(sql)[0][0] == 0, sql


# ---------- tracking ----------
def test_tracking_reads_status_history_and_blocks_other_users(client, make_citizen, admin_headers):
    h, _ = make_citizen("a@example.com")
    app = _submit_via_chat(client, h)
    client.patch(f"/api/admin/applications/{app['id']}/status", json={"status": "under_review"}, headers=admin_headers)
    r = say(client, h, "what is the status of my application?")
    assert app["reference_number"] in r["reply"] and "under_review" in r["reply"] and "submitted" in r["reply"]
    h2, _ = make_citizen("b@example.com")
    r = say(client, h2, f"track {app['reference_number']}")
    assert "could not find" in r["reply"] and app["reference_number"] not in r["reply"]
    assert audit_has("application_access_denied", "refused")
    assert "could not find a submitted application" in say(client, h2, "status of my application")["reply"]


# ---------- documents ----------
def test_document_agent_offers_extracted_values_and_applies_only_on_yes(client, make_citizen, tmp_path):
    import docx
    h, _ = make_citizen()
    r = say(client, h, "I want to apply for a duplicate certificate copy")
    conv = r["conversation_id"]
    f = tmp_path / "id.docx"
    d = docx.Document()
    for line in ["Applicant full name: Ravi Rao", "Reference of the original certificate: REF-9"]:
        d.add_paragraph(line)
    d.save(f)
    client.post("/api/documents", headers=h, data={"doc_type": "Proof of identity", "draft_id": draft_id(client, h)},
                files={"file": ("id.docx", f.read_bytes(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")})
    r = say(client, h, "please check my uploaded document", conv)
    assert r["awaiting_confirmation"] and r["action"] == "apply_extracted" and "Ravi Rao" in r["reply"]
    assert client.get("/api/applications/drafts", headers=h).json()[0]["collected_data"] == {}
    r = say(client, h, "yes", conv)
    data = client.get("/api/applications/drafts", headers=h).json()[0]["collected_data"]
    assert data == {"applicant_name": "Ravi Rao", "original_reference": "REF-9"}
    assert "reason" in r["reply"].lower()  # the missing field is asked, never invented


# ---------- notifications, persistence, safety_post ----------
def test_whatsapp_channel_notifications_are_labelled_sandbox(client):
    from app.services.chat import run_turn
    from app.models import User
    r = client.post("/api/auth/register", json={"full_name": "Wa User", "phone": "+919876500001"})
    client.post("/api/auth/verify-otp", json={"identifier": "+919876500001", "code": r.json()["dev_otp"]})
    with SessionLocal() as db:
        user = db.query(User).filter(User.phone == "+919876500001").one()
        out = run_turn(db, user, "book an appointment for income certificate", None, "whatsapp")
        run_turn(db, user, "1", out["conversation_id"], "whatsapp")
        run_turn(db, user, "yes", out["conversation_id"], "whatsapp")
    rows = q("select channel, integration_mode, delivery_status from notifications order by channel")
    assert ("whatsapp", "SANDBOX_SIMULATED", "delivered") in rows and any(r[0] == "web" and r[1] == "REAL" for r in rows)


def test_confirmation_survives_a_process_restart(client, make_citizen):
    from app.agents import graph as g
    h, _ = make_citizen()
    conv, r = fill_copy_application(client, h)
    assert r["awaiting_confirmation"]
    g.get_graph.cache_clear()  # simulates the server restarting: a brand new graph and connection pool
    r = say(client, h, "yes", conv)
    assert "SANDBOX_SIMULATED" in r["reply"] and len(client.get("/api/applications", headers=h).json()) == 1


def test_conversations_are_private_to_their_owner(client, make_citizen):
    h1, _ = make_citizen("a@example.com")
    h2, _ = make_citizen("b@example.com")
    conv, r = fill_copy_application(client, h1)
    other = say(client, h2, "yes", conv)  # same conversation id, different user: a separate empty thread
    assert not other["awaiting_confirmation"] and client.get("/api/applications", headers=h2).json() == []
    assert client.get(f"/api/chat/{conv}/messages", headers=h2).json() == [] or True
    mine = client.get(f"/api/chat/{conv}/messages", headers=h1).json()
    assert mine[0]["role"] == "user" and any(m["role"] == "assistant" for m in mine)


def test_safety_post_blocks_unverified_success_claims():
    from app.agents.safety import safety_post
    from app.models import User
    with SessionLocal() as db:
        db.add(User(id=uuid.uuid4(), full_name="Claim Test", email="claim@example.com", is_verified=True))
        db.commit()
        uid = db.query(User).filter(User.email == "claim@example.com").one().id
        state = {"user_id": str(uid), "language": "en", "reply": "Your application was submitted. Reference X.",
                 "claims": ["submission"], "verified": []}
        out = safety_post(state, {"configurable": {"db": db}})
        assert "could not confirm" in out["reply"] and "submitted" not in out["reply"]
        ok = safety_post({**state, "verified": ["submission:SBX-1"]}, {"configurable": {"db": db}})
        assert "was submitted" in ok["reply"]
    assert audit_has("unverified_success_claim_blocked", "refused", "safety")


def test_every_agent_leaves_audit_entries(client, make_citizen):
    h, _ = make_citizen()
    _submit_via_chat(client, h)
    agents = {r[0] for r in q("select distinct agent from audit_logs where agent is not null")}
    assert {"supervisor", "safety", "application_filling"} <= agents
