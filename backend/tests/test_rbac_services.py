from sqlalchemy import text

from app.core.db import engine

NEW_SERVICE = {
    "code": "test_service", "name_en": "Test Service", "name_te": "పరీక్ష సేవ", "department": "Test Dept",
    "required_fields": [{"key": "full_name", "label_en": "Name", "label_te": "పేరు"}],
    "fee_amount": "50.00",
}


def test_citizen_blocked_from_admin_and_refusal_audited(client, make_citizen):
    headers, user = make_citizen()
    assert client.get("/api/admin/users", headers=headers).status_code == 403
    assert client.post("/api/services", json=NEW_SERVICE, headers=headers).status_code == 403
    with engine.connect() as c:
        n = c.execute(text("select count(*) from audit_logs where action='rbac_denied' and outcome='refused'")).scalar()
    assert n == 2


def test_admin_service_crud(client, admin_headers):
    assert client.post("/api/services", json=NEW_SERVICE, headers=admin_headers).status_code == 201
    assert client.post("/api/services", json=NEW_SERVICE, headers=admin_headers).status_code == 409
    got = client.get("/api/services/test_service").json()
    assert got["fee_amount"] == "50.00"
    upd = client.put("/api/services/test_service", json={"fee_amount": "75.00", "verification_status": "verified"},
                     headers=admin_headers)
    assert upd.json()["fee_amount"] == "75.00" and upd.json()["verification_status"] == "verified"
    assert client.delete("/api/services/test_service", headers=admin_headers).status_code == 204
    assert client.get("/api/services/test_service").status_code == 404
    codes = [s["code"] for s in client.get("/api/services").json()]
    assert "test_service" not in codes


def test_public_service_list_and_search(client):
    all_codes = {s["code"] for s in client.get("/api/services").json()}
    assert {"income_certificate", "new_ration_card"} <= all_codes
    hits = client.get("/api/services", params={"q": "ration card"}).json()
    assert [s["code"] for s in hits] == ["new_ration_card"]
    te = client.get("/api/services", params={"q": "ఆదాయ"}).json()
    assert [s["code"] for s in te] == ["income_certificate"]


def test_seed_marks_services_as_sample_data(client):
    svc = client.get("/api/services/income_certificate").json()
    assert svc["verification_status"] == "sample_data"


def test_admin_user_management_and_audit_view(client, admin_headers, make_citizen):
    _, user = make_citizen("managed@example.com")
    users = client.get("/api/admin/users", params={"role": "citizen"}, headers=admin_headers).json()
    assert any(u["email"] == "managed@example.com" for u in users)
    r = client.patch(f"/api/admin/users/{user['id']}", json={"is_active": False}, headers=admin_headers)
    assert r.json()["is_active"] is False
    # deactivated users cannot log in again
    out = client.post("/api/auth/request-otp", json={"identifier": "managed@example.com"}).json()
    assert out["dev_otp"] is None
    logs = client.get("/api/admin/audit-logs", params={"action": "user_active_changed"}, headers=admin_headers).json()
    assert len(logs) == 1


def test_audit_log_is_append_only(client, make_citizen):
    make_citizen()
    import pytest
    from sqlalchemy.exc import DBAPIError
    with pytest.raises(DBAPIError):
        with engine.begin() as c:
            c.execute(text("update audit_logs set action='tampered'"))
    with pytest.raises(DBAPIError):
        with engine.begin() as c:
            c.execute(text("delete from audit_logs"))
