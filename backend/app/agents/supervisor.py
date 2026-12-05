import re

from app.agents.common import db_of, trace
from app.agents.messages import t
from app.models import User
from app.rag.lang import detect_language
from app.rag.service_match import infer_service_code

_CANCEL = re.compile(r"(?i)^\s*(cancel|stop|exit|quit)\b|^\s*(రద్దు|ఆపు)")
_REF = re.compile(r"\bSBX-[A-Z0-9]+-\d{8}-[A-Z0-9]{6}\b", re.I)
RULES = [
    ("thanks", r"(?i)^\s*(thanks|thank you|ok|okay|bye|goodbye)\W*$|^\s*(ధన్యవాదాలు|సరే)\W*$"),
    ("help", r"(?i)^\s*(hi|hello|hey|help|namaste|menu)\W*$|^\s*(నమస్కారం|హలో|సహాయం)\W*$"),
    ("track", r"(?i)\bstatus\b|\btrack\b|where is my|స్థితి|ట్రాక్|\bSBX-"),
    ("document_check", r"(?i)(check|read|process|verify) (my )?(uploaded )?document|i('ve| have)? uploaded|అప్‌లోడ్ చేశాను|పత్రం(ను)? తనిఖీ"),
    ("cancel_appt", r"(?i)cancel.{0,20}(appointment|booking|slot)|(appointment|అపాయింట్).{0,25}(రద్దు)|రద్దు.{0,25}అపాయింట్"),
    ("reschedule", r"(?i)reschedule|change.{0,15}(appointment|slot)|అపాయింట్.{0,25}మార్చ"),
    ("book", r"(?i)\bappointment\b|\bbook\b|\bslot\b|అపాయింట్"),
    ("pay", r"(?i)\bpay(ment)?\b|చెల్లించ|చెల్లింపు"),
    ("apply", r"(?i)\bapply\b|\bapplication\b|దరఖాస్తు"),
]
DOC_CHECK = dict(RULES)["document_check"]
QUESTIONY = {"book", "pay", "apply"}  # a question mark turns these into information requests


def resolve_language(prev: str | None, text: str, default: str, in_flow: bool = False) -> str:
    if in_flow and prev:
        return prev  # answers to form questions (names, references) say nothing about the language
    letters = [c for c in text if c.isalpha()]
    if any("\u0c00" <= c <= "\u0c7f" for c in letters):
        return "te" if detect_language(text) == "te" else (prev or default)
    if len(letters) >= 6:
        return "en"
    return prev or default  # short replies like "yes" or "12/04/1995" keep the conversation language


_QUESTION_START = re.compile(r"(?i)^\s*(what|how|when|where|why|who|which|can|could|do|does|is|are|will|should|tell me|explain)\b.{8,}|"
                             r"^\s*(ఏమిటి|ఎలా|ఎప్పుడు|ఎక్కడ|ఎందుకు|ఎవరు|ఏ ).{4,}")
_DONE = re.compile(r"(?i)\b(done|uploaded|ready|finished|complete|completed)\b|అయింది|పూర్తయింది")
_NUMBER = re.compile(r"^\s*[0-9౦-౯]{1,2}\s*[.)]?\s*$")


def classify_general(text: str) -> str:
    for intent, pattern in RULES:
        if re.search(pattern, text):
            if intent in QUESTIONY and ("?" in text or "？" in text):
                return "info"
            return intent
    return "info"


def classify(text: str, state, db=None) -> str:
    flow, awaiting = state.get("flow"), state.get("awaiting_field")
    if not (flow and awaiting):
        return classify_general(text)
    if _CANCEL.search(text):
        return "cancel_flow"
    if re.search(DOC_CHECK, text):
        return "document_check"
    cont = {"apply": "apply", "book": "appointment", "reschedule": "appointment"}[flow]
    if awaiting == "documents":  # only "done" continues this step; anything else is a normal request
        return "apply" if _DONE.search(text) else classify_general(text)
    if awaiting in ("__slot__", "__service__"):  # numbered choices: a number or a service name continues, else a normal request
        named = awaiting == "__service__" and db is not None and infer_service_code(db, text) is not None
        return cont if (_NUMBER.search(text) or named) else classify_general(text)
    # awaiting a form answer: questions go to the information agent, everything else is the answer
    if "?" in text or "？" in text or _QUESTION_START.search(text):
        return "info"
    return cont


def supervisor(state, config):
    db = db_of(config)
    text = state["input"]
    user = db.get(User, __import__("uuid").UUID(state["user_id"]))
    in_flow = bool(state.get("flow") and state.get("awaiting_field"))
    lang = resolve_language(state.get("language"), text, user.preferred_language if user else "en", in_flow)
    intent = classify(text, state, db)
    code = infer_service_code(db, text) or None
    update = {"language": lang, "intent": intent}
    if code and intent in ("apply", "book", "pay", "info", "appointment") and not (state.get("awaiting_field") and intent == "apply" and state["awaiting_field"] != "__service__"):
        update["active_service_code"] = code
    ref = _REF.search(text)
    update["tool_results"] = {"reference": ref.group().upper()} if ref else {}
    trace(db, {**state, **update}, "supervisor", "intent_classified", details={"language": lang, "service": code})
    return update


NODE_FOR = {
    "info": "rag_retrieval", "apply": "application_filling", "appointment": "appointment_booking",
    "book": "appointment_booking", "reschedule": "appointment_booking", "cancel_appt": "appointment_booking",
    "pay": "payment", "track": "application_tracking", "document_check": "document_processing",
    "help": "assistant_help", "thanks": "assistant_help", "cancel_flow": "flow_control",
}


def route_intent(state) -> str:
    return NODE_FOR[state["intent"]]


def assistant_help(state, config):
    return {"reply": t("thanks" if state.get("intent") == "thanks" else "help", state["language"])}


def flow_control(state, config):
    db = db_of(config)
    trace(db, state, "supervisor", "flow_cancelled")
    return {"reply": t("flow_cancelled", state["language"]), "flow": None, "awaiting_field": None, "options": [],
            "pending_action": None}
