from dataclasses import asdict

from app.agents.common import db_of, trace
from app.agents.messages import t
from sqlalchemy import func, select

from app.models import GovernmentService, KnowledgeDocument
from app.rag.answer import build_answer
from app.rag.retriever import Hit, RetrievalResult, retrieve


def rag_retrieval(state, config):
    """RAG Retrieval Agent: searches verified documents only, scoped to the service when one is known."""
    db = db_of(config)
    res = retrieve(db, state["input"], language=state.get("language"), service_code=state.get("active_service_code"))
    trace(db, state, "rag_retrieval", "retrieval", details={"status": res.status, "hits": len(res.hits),
                                                              "scope": res.service_scope})
    return {"tool_results": {**state.get("tool_results", {}), "retrieval": asdict(res)}}


def government_info(state, config):
    """Government Information Agent: turns retrieved text into a cited answer, or the strict fallback."""
    from app.agents.application import reask  # local import avoids a cycle
    db = db_of(config)
    r = state["tool_results"]["retrieval"]
    res = RetrievalResult(r["status"], r["language"], [Hit(**h) for h in r["hits"]], r["embedding_provider"],
                          r["service_scope"])
    ans = build_answer(state["input"], res)
    text = ans.text
    mode = {"status": ans.status, "citations": len(ans.citations)}
    if ans.status == "NOT_FOUND":
        text, mode = _not_found_reply(db, state, res, text)
    if ans.citations:
        srcs = "; ".join(f"[{c['n']}] {c['title']} ({c['department']})" for c in ans.citations)
        text += f"\n{t('sources', state['language'])}: {srcs}"
    if state.get("flow") == "apply" and state.get("awaiting_field"):
        again = reask(db, state)
        if again:
            text += f"\n\n{t('back_to', state['language'])}{again}"
    trace(db, state, "government_info", "answer_generated", details={"status": ans.status, "mode": ans.mode})
    return {"reply": text, "tool_results": {**state["tool_results"],
                                            "rag": mode}}


def _not_found_reply(db, state, res, fallback: str):
    """No verified document matched. Say why, and still be useful without inventing anything."""
    lang = state["language"]
    code = res.service_scope or state.get("active_service_code")
    svc = db.scalar(select(GovernmentService).where(GovernmentService.code == code)) if code else None
    if svc is not None:  # answer from the service list, clearly labelled as not an official document
        fee = f"{svc.fee_amount} {svc.fee_currency}" if svc.fee_amount > 0 else t("no_fee_short", lang)
        docs = ", ".join(svc.required_documents) or "-"
        text = t("catalog", lang, name=svc.name_te if lang == "te" else svc.name_en,
                 desc=svc.description_te if lang == "te" else svc.description_en, dept=svc.department,
                 docs=docs, fee=fee, status=svc.verification_status)
        return text, {"status": "CATALOG", "citations": 0}
    verified = db.scalar(select(func.count()).select_from(KnowledgeDocument)
                         .where(KnowledgeDocument.verification_status == "verified"))
    if not verified:
        return t("kb_empty", lang), {"status": "KB_EMPTY", "citations": 0}
    names = db.scalars(select(GovernmentService).where(GovernmentService.is_active.is_(True))
                       .order_by(GovernmentService.name_en)).all()
    listing = ", ".join(s.name_te if lang == "te" else s.name_en for s in names)
    return fallback + "\n" + t("fallback_services", lang, list=listing), {"status": "NOT_FOUND", "citations": 0}
