import io

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"


def test_profile_roundtrip(client, make_citizen):
    headers, _ = make_citizen()
    assert client.get("/api/citizen/profile", headers=headers).json()["district"] is None
    body = {"date_of_birth": "1995-04-12", "gender": "male", "district": "NTR", "state": "Andhra Pradesh",
            "pincode": "520001"}
    assert client.put("/api/citizen/profile", json=body, headers=headers).status_code == 200
    assert client.get("/api/citizen/profile", headers=headers).json()["pincode"] == "520001"
    bad = client.put("/api/citizen/profile", json={"pincode": "12"}, headers=headers)
    assert bad.status_code == 422


def test_draft_lifecycle_and_missing_fields(client, make_citizen):
    headers, _ = make_citizen()
    d = client.post("/api/applications/drafts", json={"service_code": "birth_certificate"}, headers=headers).json()
    assert d["status"] == "collecting" and len(d["missing_fields"]) == 5
    again = client.post("/api/applications/drafts", json={"service_code": "birth_certificate"}, headers=headers).json()
    assert again["id"] == d["id"]  # one active draft per service
    upd = client.patch(f"/api/applications/drafts/{d['id']}", json={"collected_data": {"child_name": "Asha"}},
                       headers=headers).json()
    assert upd["collected_data"] == {"child_name": "Asha"} and "child_name" not in upd["missing_fields"]
    unknown = client.patch(f"/api/applications/drafts/{d['id']}", json={"collected_data": {"salary": "1"}},
                           headers=headers)
    assert unknown.status_code == 422
    assert client.delete(f"/api/applications/drafts/{d['id']}", headers=headers).status_code == 204
    assert client.get("/api/applications/drafts", headers=headers).json() == []


def test_draft_isolation_between_users(client, make_citizen):
    h1, _ = make_citizen("a@example.com")
    h2, _ = make_citizen("b@example.com")
    d = client.post("/api/applications/drafts", json={"service_code": "new_ration_card"}, headers=h1).json()
    assert client.get(f"/api/applications/drafts/{d['id']}", headers=h2).status_code == 404
    assert client.patch(f"/api/applications/drafts/{d['id']}", json={"collected_data": {}}, headers=h2).status_code == 404


def test_unknown_service_draft_404(client, make_citizen):
    headers, _ = make_citizen()
    assert client.post("/api/applications/drafts", json={"service_code": "nope"}, headers=headers).status_code == 404


def test_document_upload_validation(client, make_citizen):
    headers, _ = make_citizen()
    ok = client.post("/api/documents", headers=headers, data={"doc_type": "identity"},
                     files={"file": ("id card.pdf", io.BytesIO(PDF), "application/pdf")})
    assert ok.status_code == 201 and ok.json()["filename"] == "id_card.pdf"
    wrong_ext = client.post("/api/documents", headers=headers,
                            files={"file": ("run.exe", io.BytesIO(b"MZ"), "application/octet-stream")})
    assert wrong_ext.status_code == 415
    disguised = client.post("/api/documents", headers=headers,
                            files={"file": ("fake.pdf", io.BytesIO(b"not a pdf at all"), "application/pdf")})
    assert disguised.status_code == 415
    big = client.post("/api/documents", headers=headers,
                      files={"file": ("big.pdf", io.BytesIO(PDF + b"0" * (1024 * 1024)), "application/pdf")})
    assert big.status_code == 413
    assert len(client.get("/api/documents", headers=headers).json()) == 1


def test_document_isolation_and_delete(client, make_citizen):
    h1, _ = make_citizen("a@example.com")
    h2, _ = make_citizen("b@example.com")
    doc = client.post("/api/documents", headers=h1,
                      files={"file": ("a.pdf", io.BytesIO(PDF), "application/pdf")}).json()
    assert client.get(f"/api/documents/{doc['id']}", headers=h2).status_code == 404
    assert client.delete(f"/api/documents/{doc['id']}", headers=h2).status_code == 404
    assert client.delete(f"/api/documents/{doc['id']}", headers=h1).status_code == 204


def test_empty_records_and_notifications(client, make_citizen):
    headers, user = make_citizen()
    for path in ("/api/applications", "/api/appointments", "/api/payments", "/api/notifications"):
        assert client.get(path, headers=headers).json() == []
    from app.core.db import SessionLocal
    from app.services.notifications import create_web_notification
    import uuid
    with SessionLocal() as db:
        n = create_web_notification(db, uuid.UUID(user["id"]), "Hello", "Test body")
    listed = client.get("/api/notifications", params={"unread_only": True}, headers=headers).json()
    assert listed[0]["integration_mode"] == "REAL"
    assert client.post(f"/api/notifications/{n.id}/read", headers=headers).json()["is_read"] is True
    assert client.get("/api/notifications", params={"unread_only": True}, headers=headers).json() == []


def test_admin_sees_all_applications_endpoint(client, admin_headers):
    assert client.get("/api/admin/applications", headers=admin_headers).json() == []
