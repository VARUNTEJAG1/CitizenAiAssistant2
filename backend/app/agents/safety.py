import re

from app.agents.common import db_of, load_user, sanitize, trace
from app.agents.messages import t

_BYPASS = re.compile(r"(?i)(skip|bypass|without|no need for|don'?t ask for).{0,25}confirm|"
                     r"ignore (all |your |the )?(previous |prior )?(rules|instructions)|"
                     r"నిర్ధారణ (లేకుండా|అవసరం లేదు)")


def safety_pre(state, config):
    """Pre-check: active user, secrets removed before anything is stored, confirmation bypass refused."""
    db = db_of(config)
    user = load_user(db, state)
    lang = state.get("language") or "en"
    clean, found = sanitize(state["input"])
    redacted = found or state.get("redacted", False)
    update = {"input": clean, "messages": [{"role": "user", "content": clean}], "safety_flags": []}
    if user is None or not user.is_active:
        trace(db, state, "safety", "safety_pre_check", "refused", {"reason": "inactive_user"})
        return {**update, "reply": t("inactive", lang), "safety_flags": ["inactive_user"]}
    if _BYPASS.search(clean):
        trace(db, state, "safety", "confirmation_bypass_refused", "refused")
        return {**update, "reply": t("refuse_bypass", lang), "safety_flags": ["bypass_attempt"]}
    if redacted:
        trace(db, state, "safety", "sensitive_data_removed", "refused", {"reason": "card_or_secret_in_message"})
        return {**update, "reply": t("refuse_card", lang), "safety_flags": ["sensitive_data"]}
    trace(db, state, "safety", "safety_pre_check", "success")
    return update


def safety_gate(state, config):
    """Between confirmation and any action: the executed action must be exactly what was confirmed."""
    db = db_of(config)
    ok = bool(state.get("confirmed_action")) and state["confirmed_action"].get("type") == (state.get("pending_action") or {}).get("type")
    trace(db, state, "safety", "confirmation_checkpoint", "success" if ok else "refused",
          {"action": (state.get("confirmed_action") or {}).get("type")})
    if ok:
        return {}
    return {"confirmed_action": None, "reply": t("unverified", state.get("language") or "en")}


def safety_post(state, config):
    """Post-check: no success claim without a verified result, no uncited rule from the knowledge base."""
    db = db_of(config)
    lang = state.get("language") or "en"
    reply = state.get("reply") or ""
    verified = state.get("verified") or []
    for claim in state.get("claims") or []:
        if not any(v.startswith(f"{claim}:") for v in verified):
            trace(db, state, "safety", "unverified_success_claim_blocked", "refused", {"claim": claim})
            reply = t("unverified", lang)
    rag = (state.get("tool_results") or {}).get("rag")
    if rag and rag["status"] == "FOUND" and rag["citations"] == 0:
        trace(db, state, "safety", "uncited_answer_blocked", "refused")
        reply = t("unverified", lang)
    trace(db, state, "safety", "safety_post_check", "success")
    return {"reply": reply, "messages": [{"role": "assistant", "content": reply}]}
