from datetime import datetime, timedelta, timezone

from sqlalchemy import text

from app.core.db import engine
from tests.helpers import BIRTH, COPY, complete_draft, submit_application, upload


def audit(action, outcome=None):
    q = "select count(*) from audit_logs where action=:a" + (" and outcome=:o" if outcome else "")
    with engine.connect() as c:
        return c.execute(text(q), {"a": action, "o": outcome}).scalar()


# ---------- applications: review and confirmation gate ----------
def test_review_blocked_until_fields_and_documents_complete(client, make_citizen):
    h, _ = make_citizen()
    d = client.post("/api/applications/drafts", json={"service_code": "birth_certificate"}, headers=h).json()
    r = client.post(f"/api/applications/drafts/{d['id']}/review", headers=h)
    assert r.status_code == 409 and len(r.json()["missing_fields"]) == 5
    client.patch(f"/api/applications/drafts/{d['id']}", json={"collected_data": BIRTH}, headers=h)
    r = client.post(f"/api/applications/drafts/{d['id']}/review", headers=h)
    assert r.status_code == 409 and r.json()["missing_documents"] == ["Hospital birth record", "Parents' identity proof"]
    upload(client, h, d["id"], "Hospital birth record")
    upload(client, h, d["id"], "parents' identity proof")  # matching ignores case
    assert client.post(f"/api/applications/drafts/{d['id']}/review", headers=h).status_code == 200


def test_confirm_without_review_is_refused_and_audited(client, make_citizen):
    h, _ = make_citizen()
    d = complete_draft(client, h, "certificate_copy", COPY, ["Proof of identity"])
    r = client.post(f"/api/applications/drafts/{d['id']}/confirm-submit", json={"review_hash": "x" * 64}, headers=h)
    assert r.status_code == 409 and r.json()["code"] == "not_reviewed"
    assert client.get("/api/applications", headers=h).json() == []
    assert audit("submission_refused", "refused") == 1


def test_wrong_hash_and_edit_after_review_are_refused(client, make_citizen):
    h, _ = make_citizen()
    d = complete_draft(client, h, "certificate_copy", COPY, ["Proof of identity"])
    rv = client.post(f"/api/applications/drafts/{d['id']}/review", headers=h).json()
    bad = client.post(f"/api/applications/drafts/{d['id']}/confirm-submit", json={"review_hash": "0" * 64}, headers=h)
    assert bad.status_code == 409 and bad.json()["code"] == "review_out_of_date"
    client.patch(f"/api/applications/drafts/{d['id']}", json={"collected_data": {"reason": "Damaged"}}, headers=h)
    stale = client.post(f"/api/applications/drafts/{d['id']}/confirm-submit",
                        json={"review_hash": rv["review_hash"]}, headers=h)
    assert stale.status_code == 409  # the edit voided the old review
    assert client.get("/api/applications", headers=h).json() == []


def test_confirmed_submit_creates_application_with_sandbox_label(client, make_citizen):
    h, user = make_citizen()
    app = submit_application(client, h)
    assert app["reference_number"].startswith("SBX-CERTIF-") and app["integration_mode"] == "SANDBOX_SIMULATED"
    tracked = client.get(f"/api/applications/track/{app['reference_number']}", headers=h).json()
    assert [e["status"] for e in tracked["events"]] == ["submitted"]
    notes = client.get("/api/notifications", headers=h).json()
    assert any("Application submitted" == n["title"] for n in notes)
    assert audit("application_submitted") == 1 and audit("draft_confirmed") == 1
    again = client.post(f"/api/applications/drafts/{tracked['id']}/confirm-submit", json={"review_hash": "x"}, headers=h)
    assert again.status_code == 404  # not a draft id


def test_portal_failure_is_reported_honestly(client, make_citizen, monkeypatch):
    from app.adapters import gov_portal_sandbox
    monkeypatch.setattr(gov_portal_sandbox, "submit_application",
                        lambda *a, **k: {"ok": False, "integration_mode": "SANDBOX_SIMULATED", "reason": "portal down"})
    h, _ = make_citizen()
    d = complete_draft(client, h, "certificate_copy", COPY, ["Proof of identity"])
    rv = client.post(f"/api/applications/drafts/{d['id']}/review", headers=h).json()
    r = client.post(f"/api/applications/drafts/{d['id']}/confirm-submit", json={"review_hash": rv["review_hash"]}, headers=h)
    assert r.status_code == 502 and "portal down" in r.json()["detail"]
    assert client.get("/api/applications", headers=h).json() == []
    assert audit("submission_failed", "error") == 1 and audit("application_submitted") == 0


def test_cannot_track_someone_elses_application(client, make_citizen):
    h1, _ = make_citizen("a@example.com")
    h2, _ = make_citizen("b@example.com")
    app = submit_application(client, h1)
    assert client.get(f"/api/applications/track/{app['reference_number']}", headers=h2).status_code == 404
    assert audit("application_access_denied", "refused") == 1


def test_field_validation_rejects_bad_dates_and_numbers(client, make_citizen):
    h, _ = make_citizen()
    d = client.post("/api/applications/drafts", json={"service_code": "birth_certificate"}, headers=h).json()
    bad = client.patch(f"/api/applications/drafts/{d['id']}", json={"collected_data": {"child_date_of_birth": "32/13/2020"}}, headers=h)
    assert bad.status_code == 422
    future = client.patch(f"/api/applications/drafts/{d['id']}", json={"collected_data": {"child_date_of_birth": "01/01/2999"}}, headers=h)
    assert future.status_code == 422
    ok = client.patch(f"/api/applications/drafts/{d['id']}", json={"collected_data": {"child_date_of_birth": "05/01/2026"}}, headers=h)
    assert ok.json()["collected_data"]["child_date_of_birth"] == "2026-01-05"


# ---------- admin status and notifications ----------
def test_admin_status_change_updates_timeline_and_notifies(client, make_citizen, admin_headers):
    h, _ = make_citizen()
    app = submit_application(client, h)
    r = client.patch(f"/api/admin/applications/{app['id']}/status", json={"status": "approved", "note": "All good"}, headers=admin_headers)
    assert r.status_code == 200
    tr = client.get(f"/api/applications/track/{app['reference_number']}", headers=h).json()
    assert tr["status"] == "approved" and [e["status"] for e in tr["events"]] == ["submitted", "approved"]
    assert any("approved" in n["body"] for n in client.get("/api/notifications", headers=h).json())
    assert client.patch(f"/api/admin/applications/{app['id']}/status", json={"status": "approved"}, headers=h).status_code == 403
    assert client.patch(f"/api/admin/applications/{app['id']}/status", json={"status": "bogus"}, headers=admin_headers).status_code == 422


# ---------- appointments ----------
def _slots(client, h, code="income_certificate"):
    return client.get("/api/appointments/slots", params={"service_code": code}, headers=h).json()["slots"]


def test_slots_booking_conflict_and_cancel(client, make_citizen):
    h1, _ = make_citizen("a@example.com")
    h2, _ = make_citizen("b@example.com")
    slots = _slots(client, h1)
    assert slots and all(datetime.fromisoformat(s).weekday() < 5 for s in slots)
    b = client.post("/api/appointments", json={"service_code": "income_certificate", "slot_start": slots[0]}, headers=h1)
    assert b.status_code == 201 and b.json()["integration_mode"] == "SANDBOX_SIMULATED"
    assert slots[0] not in _slots(client, h2)
    clash = client.post("/api/appointments", json={"service_code": "income_certificate", "slot_start": slots[0]}, headers=h2)
    assert clash.status_code == 409 and "taken" in clash.json()["detail"]
    off = client.post("/api/appointments", json={"service_code": "income_certificate", "slot_start": "2030-01-01T03:00:00+05:30"}, headers=h2)
    assert off.status_code == 409
    c = client.post(f"/api/appointments/{b.json()['id']}/cancel", headers=h1)
    assert c.json()["status"] == "cancelled" and slots[0] in _slots(client, h2)
    assert client.post(f"/api/appointments/{b.json()['id']}/cancel", headers=h2).status_code == 404


def test_reschedule_and_cutoff_rule(client, make_citizen):
    h, user = make_citizen()
    slots = _slots(client, h)
    b = client.post("/api/appointments", json={"service_code": "income_certificate", "slot_start": slots[0]}, headers=h).json()
    r = client.post(f"/api/appointments/{b['id']}/reschedule", json={"slot_start": slots[3]}, headers=h)
    assert r.status_code == 200 and datetime.fromisoformat(r.json()["slot_start"]) == datetime.fromisoformat(slots[3])
    assert r.json()["booking_reference"] == b["booking_reference"]
    # force the slot inside the 2 hour cutoff
    with engine.begin() as c:
        c.execute(text("update appointments set slot_start=:t where id=:i"),
                  {"t": datetime.now(timezone.utc) + timedelta(minutes=30), "i": b["id"]})
    refused = client.post(f"/api/appointments/{b['id']}/cancel", headers=h)
    assert refused.status_code == 409 and "2 hours" in refused.json()["detail"]
    assert audit("appointment_cancel_refused", "refused") == 1


# ---------- payments ----------
def test_payment_requires_current_quote_and_verifies_signature(client, make_citizen):
    h, _ = make_citizen()
    app = submit_application(client, h)
    q = client.get("/api/payments/quote", params={"application_id": app["id"]}, headers=h).json()
    assert q["amount"] == "100.00"
    stale = client.post("/api/payments", json={"application_id": app["id"], "quote_token": "nope"}, headers=h)
    assert stale.status_code == 409 and stale.json()["code"] == "stale_quote"
    p = client.post("/api/payments", json={"application_id": app["id"], "quote_token": q["quote_token"]}, headers=h)
    assert p.status_code == 201 and p.json()["status"] == "pending" and p.json()["integration_mode"] == "SANDBOX_SIMULATED"
    assert client.post("/api/payments", json={"application_id": app["id"], "quote_token": q["quote_token"]}, headers=h).status_code == 409
    pid = p.json()["id"]
    assert client.get(f"/api/payments/{pid}/receipt", headers=h).status_code == 409  # not paid yet
    forged = client.post(f"/api/payments/{pid}/verify", json={"gateway_payment_id": "pay_x", "signature": "forged"}, headers=h)
    assert forged.json()["status"] == "failed" and forged.json()["receipt_number"] is None


def test_successful_payment_issues_receipt_once(client, make_citizen):
    h, _ = make_citizen()
    app = submit_application(client, h)
    q = client.get("/api/payments/quote", params={"application_id": app["id"]}, headers=h).json()
    pid = client.post("/api/payments", json={"application_id": app["id"], "quote_token": q["quote_token"]}, headers=h).json()["id"]
    cb = client.post(f"/api/payments/{pid}/sandbox-checkout", json={"outcome": "success"}, headers=h).json()
    done = client.post(f"/api/payments/{pid}/verify", json={"gateway_payment_id": cb["payment_id"], "signature": cb["signature"]}, headers=h).json()
    assert done["status"] == "success" and done["receipt_number"].startswith("RCPT-")
    rc = client.get(f"/api/payments/{pid}/receipt", headers=h).json()
    assert rc["application_reference"] == app["reference_number"] and "Test-mode" in rc["notice"]
    assert client.get("/api/payments/quote", params={"application_id": app["id"]}, headers=h).status_code == 409  # already paid
    assert client.post(f"/api/payments/{pid}/verify", json={"gateway_payment_id": cb["payment_id"], "signature": cb["signature"]}, headers=h).status_code == 409


def test_declined_payment_fails_without_receipt(client, make_citizen):
    h, _ = make_citizen()
    app = submit_application(client, h)
    q = client.get("/api/payments/quote", params={"application_id": app["id"]}, headers=h).json()
    pid = client.post("/api/payments", json={"application_id": app["id"], "quote_token": q["quote_token"]}, headers=h).json()["id"]
    cb = client.post(f"/api/payments/{pid}/sandbox-checkout", json={"outcome": "failure"}, headers=h).json()
    assert cb["ok"] is False
    done = client.post(f"/api/payments/{pid}/verify", json={}, headers=h).json()
    assert done["status"] == "failed" and done["receipt_number"] is None
    assert audit("payment_failed", "error") == 1


def test_no_fee_service_cannot_be_paid_and_payment_isolated(client, make_citizen):
    h1, _ = make_citizen("a@example.com")
    h2, _ = make_citizen("b@example.com")
    free = submit_application(client, h1, "birth_certificate", BIRTH, ("Hospital birth record", "Parents' identity proof"))
    r = client.get("/api/payments/quote", params={"application_id": free["id"]}, headers=h1)
    assert r.status_code == 409 and r.json()["code"] == "no_fee"
    paid = submit_application(client, h1)
    assert client.get("/api/payments/quote", params={"application_id": paid["id"]}, headers=h2).status_code == 404


def test_payment_model_has_no_card_columns():
    with engine.connect() as c:
        cols = {r[0] for r in c.execute(text("select column_name from information_schema.columns where table_name='payments'"))}
    assert not any(w in " ".join(cols) for w in ("card", "cvv", "pan", "otp"))


# ---------- documents ----------
def test_document_processing_proposes_only_labelled_valid_values(client, make_citizen, tmp_path):
    import docx
    h, _ = make_citizen()
    d = client.post("/api/applications/drafts", json={"service_code": "certificate_copy"}, headers=h).json()
    f = tmp_path / "id.docx"
    doc = docx.Document()
    for line in ["Applicant full name: Ravi Rao", "Reference of the original certificate: REF-9", "Random note: ignore me"]:
        doc.add_paragraph(line)
    doc.save(f)
    r = client.post("/api/documents", headers=h, data={"doc_type": "Proof of identity", "draft_id": d["id"]},
                    files={"file": ("id.docx", f.read_bytes(),
                                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document")})
    out = client.post(f"/api/documents/{r.json()['id']}/process", headers=h).json()
    assert out["status"] == "extracted"
    assert out["proposed_fields"] == {"applicant_name": "Ravi Rao", "original_reference": "REF-9"}
    assert "reason" not in out["proposed_fields"]  # nothing is invented for the missing field
