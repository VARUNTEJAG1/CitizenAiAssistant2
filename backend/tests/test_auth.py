from sqlalchemy import text

from app.core.db import engine


def audit_actions():
    with engine.connect() as c:
        return [r[0] for r in c.execute(text("select action from audit_logs order by created_at"))]


def test_register_verify_and_me(client):
    r = client.post("/api/auth/register", json={"full_name": "Ravi Kumar", "phone": "+91 98765 43210",
                                                "preferred_language": "te"})
    assert r.status_code == 201
    assert r.json()["delivery"] == "SANDBOX_SIMULATED"
    v = client.post("/api/auth/verify-otp", json={"identifier": "+919876543210", "code": r.json()["dev_otp"]})
    assert v.status_code == 200
    token = v.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).json()
    assert me["role"] == "citizen" and me["is_verified"] and me["preferred_language"] == "te"
    assert {"user_registered", "login_success"} <= set(audit_actions())


def test_register_requires_contact_and_rejects_duplicates(client):
    assert client.post("/api/auth/register", json={"full_name": "No Contact"}).status_code == 422
    body = {"full_name": "Dup User", "email": "dup@example.com"}
    assert client.post("/api/auth/register", json=body).status_code == 201
    assert client.post("/api/auth/register", json=body).status_code == 409


def test_wrong_otp_refused_and_audited(client):
    client.post("/api/auth/register", json={"full_name": "Wrong Code", "email": "w@example.com"})
    r = client.post("/api/auth/verify-otp", json={"identifier": "w@example.com", "code": "000000"})
    assert r.status_code == 401
    assert "otp_failed" in audit_actions()


def test_otp_locks_after_max_attempts(client):
    code = client.post("/api/auth/register", json={"full_name": "Lock Me", "email": "l@example.com"}).json()["dev_otp"]
    wrong = "111111" if code != "111111" else "222222"
    for _ in range(5):
        client.post("/api/auth/verify-otp", json={"identifier": "l@example.com", "code": wrong})
    r = client.post("/api/auth/verify-otp", json={"identifier": "l@example.com", "code": code})
    assert r.status_code == 401


def test_otp_cannot_be_reused(client):
    code = client.post("/api/auth/register", json={"full_name": "Reuse", "email": "r@example.com"}).json()["dev_otp"]
    body = {"identifier": "r@example.com", "code": code}
    assert client.post("/api/auth/verify-otp", json=body).status_code == 200
    assert client.post("/api/auth/verify-otp", json=body).status_code == 401


def test_request_otp_does_not_reveal_unknown_accounts(client):
    r = client.post("/api/auth/request-otp", json={"identifier": "ghost@example.com"})
    assert r.status_code == 200 and r.json()["dev_otp"] is None


def test_unauthenticated_and_bad_token(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer nope"}).status_code == 401
