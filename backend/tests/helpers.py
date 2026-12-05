import io

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
BIRTH = {"child_name": "Asha Rao", "child_date_of_birth": "2026-01-05", "place_of_birth": "Vijayawada",
         "father_name": "Ravi Rao", "mother_name": "Latha Rao"}
COPY = {"applicant_name": "Ravi Rao", "original_reference": "REF-1234", "reason": "Lost original"}


def upload(client, headers, draft_id, doc_type):
    r = client.post("/api/documents", headers=headers, data={"doc_type": doc_type, "draft_id": draft_id},
                    files={"file": ("d.pdf", io.BytesIO(PDF), "application/pdf")})
    assert r.status_code == 201, r.text
    return r.json()


def complete_draft(client, headers, code, data, docs):
    d = client.post("/api/applications/drafts", json={"service_code": code}, headers=headers).json()
    client.patch(f"/api/applications/drafts/{d['id']}", json={"collected_data": data}, headers=headers)
    for dt in docs:
        upload(client, headers, d["id"], dt)
    return d


def submit_application(client, headers, code="certificate_copy", data=COPY, docs=("Proof of identity",)):
    d = complete_draft(client, headers, code, data, docs)
    rv = client.post(f"/api/applications/drafts/{d['id']}/review", headers=headers).json()
    r = client.post(f"/api/applications/drafts/{d['id']}/confirm-submit", json={"review_hash": rv["review_hash"]},
                    headers=headers)
    assert r.status_code == 201, r.text
    return r.json()
