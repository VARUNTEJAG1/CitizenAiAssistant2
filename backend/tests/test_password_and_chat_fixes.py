import pytest
from sqlalchemy import text

from app.core.config import get_settings
from app.core.db import SessionLocal, engine
from app.rag import ingest_samples

PW = "correct-horse-9"


@pytest.fixture
def pw_mode(monkeypatch):
    monkeypatch.setattr(get_settings(), "auth_mode", "password")
    monkeypatch.setattr(get_settings(), "require_documents", False)


def q(sql, **p):
    with engine.connect() as c:
        return c.execute(text(sql), p).fetchall()


def register(client, email="pw@example.com", password=PW, **extra):
    return client.post("/api/auth/register", json={"full_name": "Pw User", "email": email, "password": password, **extra})


def headers(client, email="pw@example.com"):
    r = register(client, email)
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def say(client, h, msg, conv=None):
    r = client.post("/api/chat", json={"message": msg, **({"conversation_id": conv} if conv else {})}, headers=h)
    assert r.status_code == 200, r.text
    return r.json()


# ---------------- password sign-in ----------------
def test_register_with_password_signs_in_immediately(client, pw_mode):
    r = register(client)
    assert r.status_code == 201 and r.json()["user"]["is_verified"] is True
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"}).json()
    assert me["email"] == "pw@example.com"
    assert q("select password_hash from users where email='pw@example.com'")[0][0].startswith("scrypt$")  # never plain text


def test_register_needs_a_real_password(client, pw_mode):
    assert client.post("/api/auth/register", json={"full_name": "No Pw", "email": "n@example.com"}).status_code == 422
    assert register(client, "short@example.com", "abc").status_code == 422
    assert register(client).status_code == 201
    assert register(client).status_code == 409


def test_login_with_email_or_phone(client, pw_mode):
    register(client, "both@example.com", phone="+91 98765 11111")
    for ident in ("both@example.com", "BOTH@example.com", "+919876511111"):
        r = client.post("/api/auth/login", json={"identifier": ident, "password": PW})
        assert r.status_code == 200 and r.json()["access_token"], ident


def test_wrong_password_is_generic_and_audited(client, pw_mode):
    register(client)
    wrong = client.post("/api/auth/login", json={"identifier": "pw@example.com", "password": "nope-nope"})
    unknown = client.post("/api/auth/login", json={"identifier": "ghost@example.com", "password": "nope-nope"})
    assert wrong.status_code == unknown.status_code == 401 and wrong.json() == unknown.json()
    assert q("select count(*) from audit_logs where action='login_failed' and outcome='refused'")[0][0] == 1


def test_account_locks_after_five_wrong_passwords(client, pw_mode):
    register(client)
    for _ in range(5):
        client.post("/api/auth/login", json={"identifier": "pw@example.com", "password": "wrong-wrong"})
    r = client.post("/api/auth/login", json={"identifier": "pw@example.com", "password": PW})
    assert r.status_code == 429  # even the right password is refused while locked


def test_otp_endpoints_are_off_in_password_mode(client, pw_mode):
    register(client)
    assert client.post("/api/auth/request-otp", json={"identifier": "pw@example.com"}).status_code == 404
    assert client.post("/api/auth/verify-otp", json={"identifier": "pw@example.com", "code": "123456"}).status_code == 404


def test_password_login_is_off_in_otp_mode(client):
    assert client.post("/api/auth/login", json={"identifier": "a@example.com", "password": "whatever1"}).status_code == 404


def test_admin_signs_in_with_the_seeded_password_and_citizens_cannot_use_admin_routes(client, pw_mode):
    r = client.post("/api/auth/login", json={"identifier": "admin@example.gov", "password": "Admin-Test-123"})
    assert r.status_code == 200 and r.json()["user"]["role"] == "admin"
    admin_h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get("/api/admin/users", headers=admin_h).status_code == 200
    assert client.get("/api/admin/users", headers=headers(client)).status_code == 403


def test_change_password_and_admin_reset(client, pw_mode):
    h = headers(client)
    assert client.post("/api/auth/change-password", json={"current_password": "bad-bad-bad", "new_password": "brand-new-pass"}, headers=h).status_code == 400
    assert client.post("/api/auth/change-password", json={"current_password": PW, "new_password": "brand-new-pass"}, headers=h).status_code == 204
    assert client.post("/api/auth/login", json={"identifier": "pw@example.com", "password": PW}).status_code == 401
    assert client.post("/api/auth/login", json={"identifier": "pw@example.com", "password": "brand-new-pass"}).status_code == 200
    admin = client.post("/api/auth/login", json={"identifier": "admin@example.gov", "password": "Admin-Test-123"}).json()
    ah = {"Authorization": f"Bearer {admin['access_token']}"}
    uid = client.get("/api/auth/me", headers=h).json()["id"]
    assert client.post(f"/api/admin/users/{uid}/reset-password", json={"new_password": "reset-by-admin"}, headers=ah).status_code == 204
    assert client.post("/api/auth/login", json={"identifier": "pw@example.com", "password": "reset-by-admin"}).status_code == 200
    assert client.post(f"/api/admin/users/{uid}/reset-password", json={"new_password": "x"}, headers=headers(client, "o@example.com")).status_code == 403


def test_password_registered_phone_user_can_use_whatsapp(client, pw_mode):
    import hashlib, hmac, json
    register(client, "wa@example.com", phone="+919876522222")
    body = json.dumps({"message_id": "wamid.pw1", "from": "+919876522222", "text": "hello"}).encode()
    sig = "sha256=" + hmac.new(b"test-webhook-secret", body, hashlib.sha256).hexdigest()
    r = client.post("/api/webhooks/whatsapp", content=body, headers={"X-Signature": sig, "Content-Type": "application/json"})
    assert r.status_code == 200 and "I can answer questions" in r.json()["reply"]


# ---------------- chat no longer repeats itself or asks for documents ----------------
def fill_service(client, h, answers):
    r = say(client, h, "I want to apply for a duplicate certificate copy")
    conv = r["conversation_id"]
    for a in answers:
        r = say(client, h, a, conv)
    return conv, r


def test_application_goes_straight_to_review_without_asking_for_documents(client, pw_mode):
    h = headers(client)
    conv, r = fill_service(client, h, ["Ravi Rao", "REF-1234", "Lost original"])
    assert r["awaiting_confirmation"] and "Proof of identity" in r["reply"]  # listed as a reminder only
    assert "Not uploaded yet" in r["reply"] and "upload these documents" not in r["reply"]
    r = say(client, h, "YES", conv)
    assert "SANDBOX_SIMULATED" in r["reply"] and len(client.get("/api/applications", headers=h).json()) == 1


def test_rest_review_also_works_without_documents(client, pw_mode):
    h = headers(client)
    d = client.post("/api/applications/drafts", json={"service_code": "certificate_copy"}, headers=h).json()
    client.patch(f"/api/applications/drafts/{d['id']}", json={"collected_data": {"applicant_name": "Ravi Rao", "original_reference": "R1", "reason": "Lost"}}, headers=h)
    rv = client.post(f"/api/applications/drafts/{d['id']}/review", headers=h)
    assert rv.status_code == 200 and rv.json()["missing_documents"] == ["Proof of identity"]
    ok = client.post(f"/api/applications/drafts/{d['id']}/confirm-submit", json={"review_hash": rv.json()["review_hash"]}, headers=h)
    assert ok.status_code == 201


def test_a_conversation_stuck_on_the_documents_step_still_answers_other_questions(client, pw_mode, monkeypatch):
    ingest_samples.run()
    monkeypatch.setattr(get_settings(), "require_documents", True)  # the old strict behaviour
    h = headers(client)
    conv, r = fill_service(client, h, ["Ravi Rao", "REF-1234", "Lost original"])
    assert "upload these documents" in r["reply"]
    replies = {r["reply"]}
    for msg in ("how long does an income certificate take", "hello", "ration card documents", "thanks"):
        out = say(client, h, msg, conv)["reply"]
        assert "upload these documents" not in out, msg
        replies.add(out)
    assert len(replies) == 5  # five different questions, five different answers
    assert "15 working days" in say(client, h, "how long does an income certificate take", conv)["reply"]


def test_no_two_different_questions_get_the_same_reply(client, pw_mode):
    ingest_samples.run()
    h = headers(client)
    qs = ["how long does an income certificate take", "what documents do I need for a ration card",
          "what is the deadline to register a birth", "fee for birth registration", "hello", "thanks"]
    replies = [say(client, h, m)["reply"] for m in qs]
    assert len(set(replies)) == len(qs)


def test_service_list_answers_when_no_document_matches(client, pw_mode):
    h = headers(client)  # knowledge base is empty here
    r = say(client, h, "tell me about the residence certificate")["reply"]
    assert "Residence Certificate" in r and "Proof of address" in r and "not an official document" in r and "sample_data" in r
    other = say(client, h, "tell me about the new ration card")["reply"]
    assert "Household photo" in other and other != r
    fee = say(client, h, "what is the fee for a duplicate certificate copy")["reply"]
    assert "100.00 INR" in fee


def test_empty_knowledge_base_is_explained_not_hidden(client, pw_mode):
    h = headers(client)
    r = say(client, h, "how do I get an old age pension")["reply"]
    assert "no verified official documents" in r


def test_unknown_topic_with_documents_loaded_lists_services(client, pw_mode):
    ingest_samples.run()
    h = headers(client)
    r = say(client, h, "how do I renew a driving licence")["reply"]
    assert "could not find" in r and "Income Certificate" in r


def test_a_question_without_a_question_mark_during_the_form_is_not_stored_as_an_answer(client, pw_mode):
    ingest_samples.run()
    h = headers(client)
    r = say(client, h, "I want to apply for income certificate")
    conv = r["conversation_id"]
    r = say(client, h, "tell me how long an income certificate takes", conv)
    assert "15 working days" in r["reply"] and "Back to your application" in r["reply"]
    r = say(client, h, "what documents do I need for this application", conv)
    assert client.get("/api/applications/drafts", headers=h).json()[0]["collected_data"] == {}


def test_slot_menu_does_not_trap_other_questions(client, pw_mode):
    ingest_samples.run()
    h = headers(client)
    r = say(client, h, "book an appointment for income certificate")
    conv = r["conversation_id"]
    out = say(client, h, "how long does an income certificate take", conv)["reply"]
    assert "15 working days" in out and "reply with one of the numbers" not in out
    assert say(client, h, "1", conv)["awaiting_confirmation"]  # the slot menu is still there


def test_sample_documents_load_only_when_the_knowledge_base_is_empty():
    ingest_samples.run_if_empty()
    n = q("select count(*) from knowledge_documents")[0][0]
    assert n == 6
    ingest_samples.run_if_empty()
    assert q("select count(*) from knowledge_documents")[0][0] == n
