import io
from pathlib import Path

import pytest
from sqlalchemy import text

from app.core.db import SessionLocal, engine
from app.rag import ingest_samples
from app.rag.answer import NOT_FOUND_TEXT, build_answer
from app.rag.chunking import chunk_text
from app.rag.lang import detect_language
from app.rag.loaders import load_pages
from app.rag.retriever import retrieve

SAMPLES = Path(__file__).resolve().parents[2] / "sample_docs"


@pytest.fixture
def samples():
    ingest_samples.run()


def ask(client, headers, q, **extra):
    r = client.post("/api/rag/query", json={"query": q, **extra}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


# ---- loaders, chunking, language ----
def test_loaders_read_pdf_docx_txt():
    assert "21 days" in load_pages(SAMPLES / "birth_certificate_en.pdf")[0][1]
    assert "30 working days" in load_pages(SAMPLES / "new_ration_card_en.docx")[0][1]
    assert "15 working days" in load_pages(SAMPLES / "income_certificate_en.txt")[0][1]
    assert "15 పని దినాల్లో" in load_pages(SAMPLES / "income_certificate_te.txt")[0][1]


def test_chunking_splits_telugu_and_english():
    te = load_pages(SAMPLES / "income_certificate_te.txt")[0][1]
    chunks = chunk_text(te, max_chars=120)
    assert len(chunks) > 1 and all(len(c) < 300 for c in chunks)
    assert chunk_text("") == []


def test_language_detection():
    assert detect_language("How long does it take?") == "en"
    assert detect_language("ఎన్ని రోజులు పడుతుంది?") == "te"
    assert detect_language("12345") == "en"


# ---- retrieval and answers ----
def test_english_question_gets_cited_answer(client, make_citizen, samples):
    headers, _ = make_citizen()
    r = ask(client, headers, "How long does an income certificate take?")
    assert r["status"] == "FOUND" and r["language"] == "en"
    assert "15 working days" in r["answer"] and "[1]" in r["answer"]
    top = r["citations"][0]
    assert top["title"].startswith("Income Certificate") and top["department"] == "Revenue Department"
    assert top["verification_status"] == "verified" and top["excerpt"]
    assert r["answer_mode"] == "extractive" and r["integration_mode"] == "LOCAL_FALLBACK"


def test_telugu_question_gets_telugu_answer(client, make_citizen, samples):
    headers, _ = make_citizen()
    r = ask(client, headers, "ఆదాయ ధృవీకరణ పత్రం ఎన్ని రోజుల్లో వస్తుంది?")
    assert r["status"] == "FOUND" and r["language"] == "te"
    assert "15 పని దినాల్లో" in r["answer"]
    assert r["citations"][0]["title"].endswith("(నమూనా)")


def test_documents_across_all_three_formats_are_searchable(client, make_citizen, samples):
    headers, _ = make_citizen()
    docx_hit = ask(client, headers, "What documents do I need for a ration card?")
    assert docx_hit["status"] == "FOUND" and "household photo" in docx_hit["answer"]
    pdf_hit = ask(client, headers, "What is the deadline to register a birth?")
    assert pdf_hit["status"] == "FOUND" and "21 days" in pdf_hit["answer"]
    assert pdf_hit["citations"][0]["page"] == 1


@pytest.mark.parametrize("q,lang", [
    ("What is the capital of France?", "en"),
    ("How do I renew my driving licence?", "en"),
    ("pension scheme for senior citizens", "en"),
    ("ఈ రోజు వాతావరణం ఎలా ఉంది?", "te"),
    ("ఉద్యోగ నోటిఫికేషన్ ఎప్పుడు వస్తుంది?", "te"),
])
def test_unknown_topics_return_strict_fallback(client, make_citizen, samples, q, lang):
    headers, _ = make_citizen()
    r = ask(client, headers, q)
    assert r["status"] == "NOT_FOUND" and r["citations"] == []
    assert r["answer"] == NOT_FOUND_TEXT[lang] and r["language"] == lang


def test_service_filter_limits_sources(client, make_citizen, samples):
    headers, _ = make_citizen()
    r = ask(client, headers, "How long does it take?", service_code="new_ration_card")
    assert r["status"] == "FOUND"
    assert {c["service_code"] for c in r["citations"]} == {"new_ration_card"}


def test_empty_knowledge_base_returns_not_found(client, make_citizen):
    headers, _ = make_citizen()
    assert ask(client, headers, "How long does an income certificate take?")["status"] == "NOT_FOUND"


def test_rag_requires_login(client):
    assert client.post("/api/rag/query", json={"query": "hello there"}).status_code == 401


# ---- verification gate ----
def test_unverified_documents_are_never_used(client, make_citizen, admin_headers, samples):
    headers, _ = make_citizen()
    docs = client.get("/api/admin/knowledge-documents", headers=admin_headers).json()
    for d in docs:
        if d["title"].startswith("Income Certificate"):
            r = client.patch(f"/api/admin/knowledge-documents/{d['id']}/verification",
                             json={"verification_status": "unverified"}, headers=admin_headers)
            assert r.status_code == 200
    assert ask(client, headers, "How long does an income certificate take?")["status"] == "NOT_FOUND"


# ---- citation enforcement ----
class FakeLLM:
    name = "gemini"

    def __init__(self, reply=None, fail=False):
        self.reply, self.fail = reply, fail

    def generate(self, prompt):
        if self.fail:
            raise RuntimeError("network down")
        return self.reply


def _result():
    with SessionLocal() as db:
        ingest_samples.run()
        return retrieve(db, "How long does an income certificate take?")


def test_llm_answer_with_valid_citation_is_used(samples):
    q = "How long does an income certificate take?"
    with SessionLocal() as db:
        res = retrieve(db, q)
    a = build_answer(q, res, FakeLLM("It takes 15 working days [1]."))
    assert a.mode == "gemini" and a.text == "It takes 15 working days [1]."


@pytest.mark.parametrize("reply", ["It takes 15 days.", "It takes 15 days [9].", ""])
def test_llm_answer_without_valid_citation_is_replaced(samples, reply):
    q = "How long does an income certificate take?"
    with SessionLocal() as db:
        res = retrieve(db, q)
    a = build_answer(q, res, FakeLLM(reply))
    assert a.mode == "extractive_fallback" and "[1]" in a.text and "15 working days" in a.text


def test_llm_failure_falls_back_to_extractive(samples):
    q = "How long does an income certificate take?"
    with SessionLocal() as db:
        res = retrieve(db, q)
    a = build_answer(q, res, FakeLLM(fail=True))
    assert a.mode == "extractive_fallback" and a.status == "FOUND"


def test_llm_is_not_called_when_nothing_found():
    with SessionLocal() as db:
        res = retrieve(db, "What is the capital of France?")
    a = build_answer("What is the capital of France?", res, FakeLLM(fail=True))
    assert a.status == "NOT_FOUND" and a.mode == "none"


# ---- admin upload / delete and audit ----
def test_admin_upload_starts_unverified_then_verifies(client, make_citizen, admin_headers):
    headers, _ = make_citizen()
    content = (SAMPLES / "income_certificate_en.txt").read_bytes()
    up = client.post("/api/admin/knowledge-documents", headers=admin_headers,
                     data={"title": "Uploaded Guide", "department": "Revenue Department",
                           "service_code": "income_certificate", "language": "en"},
                     files={"file": ("guide.txt", io.BytesIO(content), "text/plain")})
    assert up.status_code == 201
    doc = up.json()
    assert doc["verification_status"] == "unverified" and doc["chunk_count"] > 0
    assert ask(client, headers, "How long does an income certificate take?")["status"] == "NOT_FOUND"
    client.patch(f"/api/admin/knowledge-documents/{doc['id']}/verification",
                 json={"verification_status": "verified"}, headers=admin_headers)
    found = ask(client, headers, "How long does an income certificate take?")
    assert found["status"] == "FOUND" and found["citations"][0]["title"] == "Uploaded Guide"
    assert client.delete(f"/api/admin/knowledge-documents/{doc['id']}", headers=admin_headers).status_code == 204
    assert ask(client, headers, "How long does an income certificate take?")["status"] == "NOT_FOUND"


def test_admin_upload_validation_and_rbac(client, make_citizen, admin_headers):
    headers, _ = make_citizen()
    form = {"title": "T", "department": "D"}
    f = lambda name, b: {"file": (name, io.BytesIO(b), "text/plain")}
    assert client.post("/api/admin/knowledge-documents", headers=headers, data=form,
                       files=f("a.txt", b"hello world.")).status_code == 403
    assert client.post("/api/admin/knowledge-documents", headers=admin_headers, data=form,
                       files=f("a.exe", b"MZ")).status_code == 415
    assert client.post("/api/admin/knowledge-documents", headers=admin_headers, data=form,
                       files=f("empty.txt", b"   \n")).status_code == 422
    assert client.post("/api/admin/knowledge-documents", headers=admin_headers, data=form,
                       files=f("bad.pdf", b"not really a pdf")).status_code == 422
    assert client.post("/api/admin/knowledge-documents", headers=admin_headers, data=form,
                       files=f("big.txt", b"a. " * 500000)).status_code == 413
    assert client.get("/api/admin/knowledge-documents", headers=admin_headers).json() == []


def test_rag_queries_are_audited_without_query_text(client, make_citizen, samples):
    headers, _ = make_citizen()
    ask(client, headers, "How long does an income certificate take?")
    ask(client, headers, "What is the capital of France?")
    with engine.connect() as c:
        rows = c.execute(text("select details::text from audit_logs where action='rag_query' "
                              "and agent='rag_retrieval' order by created_at")).scalars().all()
    assert len(rows) == 2
    assert '"status": "FOUND"' in rows[0] and '"status": "NOT_FOUND"' in rows[1]
    assert not any("income" in r.lower() and "How long" in r for r in rows)


def test_question_naming_a_service_never_uses_another_services_documents(client, make_citizen, admin_headers,
                                                                        samples):
    headers, _ = make_citizen()
    r = ask(client, headers, "How long does an income certificate take?")
    assert r["service_scope"] == "income_certificate"
    assert {c["service_code"] for c in r["citations"]} == {"income_certificate"}
    # With every income document unverified, other services' "processing time" lines must not leak in.
    for d in client.get("/api/admin/knowledge-documents", headers=admin_headers).json():
        if d["service_code"] == "income_certificate":
            client.patch(f"/api/admin/knowledge-documents/{d['id']}/verification",
                         json={"verification_status": "unverified"}, headers=admin_headers)
    blocked = ask(client, headers, "How long does an income certificate take?")
    assert blocked["status"] == "NOT_FOUND" and blocked["citations"] == []


def test_telugu_service_name_scopes_too(client, make_citizen, samples):
    headers, _ = make_citizen()
    r = ask(client, headers, "రేషన్ కార్డుకు ఏ పత్రాలు కావాలి?")
    assert r["service_scope"] == "new_ration_card"
    assert {c["service_code"] for c in r["citations"]} == {"new_ration_card"}


def test_query_expansion_stays_in_the_questions_language():
    from app.rag.embeddings import expand_query
    en = expand_query("How long does it take?")
    te = expand_query("ఎన్ని రోజుల్లో వస్తుంది?")
    assert "processing time" in en and detect_language(en) == "en"
    assert "ప్రాసెసింగ్ సమయం" in te and "processing" not in te
