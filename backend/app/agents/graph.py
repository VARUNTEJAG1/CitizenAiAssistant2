from functools import lru_cache

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph import END, START, StateGraph
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.agents.application import application_filling
from app.agents.appointments import appointment_booking, execute_appointment
from app.agents.confirmation import application_submit, human_confirmation
from app.agents.documents import document_apply, document_processing
from app.agents.info_agents import government_info, rag_retrieval
from app.agents.notification import notification_agent
from app.agents.payments import payment_agent, payment_execute
from app.agents.safety import safety_gate, safety_post, safety_pre
from app.agents.state import ChatState
from app.agents.supervisor import assistant_help, flow_control, route_intent, supervisor
from app.agents.tracking import tracking_agent
from app.core.config import get_settings

EXECUTORS = {"submit_application": "application_submit", "book_appointment": "appointment_execute",
             "reschedule_appointment": "appointment_execute", "cancel_appointment": "appointment_execute",
             "pay": "payment_execute", "apply_extracted": "document_apply"}


def _after_agent(state) -> str:
    return "human_confirmation" if state.get("pending_action") else "safety_post"


def _after_confirmation(state) -> str:
    return "safety_gate" if state.get("confirmed_action") else "safety_post"


def _after_gate(state) -> str:
    act = state.get("confirmed_action")
    return EXECUTORS[act["type"]] if act else "safety_post"


def build_graph(checkpointer):
    g = StateGraph(ChatState)
    nodes = {
        "safety_pre": safety_pre, "supervisor": supervisor, "rag_retrieval": rag_retrieval,
        "government_info": government_info, "application_filling": application_filling,
        "appointment_booking": appointment_booking, "payment": payment_agent,
        "application_tracking": tracking_agent, "document_processing": document_processing,
        "assistant_help": assistant_help, "flow_control": flow_control, "human_confirmation": human_confirmation,
        "safety_gate": safety_gate, "application_submit": application_submit,
        "appointment_execute": execute_appointment, "payment_execute": payment_execute,
        "document_apply": document_apply, "notification": notification_agent, "safety_post": safety_post,
    }
    for name, fn in nodes.items():
        g.add_node(name, fn)
    g.add_edge(START, "safety_pre")
    g.add_conditional_edges("safety_pre", lambda s: "safety_post" if s.get("reply") else "supervisor",
                            ["safety_post", "supervisor"])
    g.add_conditional_edges("supervisor", route_intent, sorted(set(__import__("app.agents.supervisor", fromlist=["NODE_FOR"]).NODE_FOR.values())))
    g.add_edge("rag_retrieval", "government_info")
    g.add_edge("government_info", "safety_post")
    for n in ("application_filling", "appointment_booking", "payment", "document_processing"):
        g.add_conditional_edges(n, _after_agent, ["human_confirmation", "safety_post"])
    for n in ("application_tracking", "assistant_help", "flow_control"):
        g.add_edge(n, "safety_post")
    g.add_conditional_edges("human_confirmation", _after_confirmation, ["safety_gate", "safety_post"])
    g.add_conditional_edges("safety_gate", _after_gate, sorted(set(EXECUTORS.values())) + ["safety_post"])
    for n in ("application_submit", "appointment_execute", "payment_execute", "document_apply"):
        g.add_edge(n, "notification")
    g.add_edge("notification", "safety_post")
    g.add_edge("safety_post", END)
    return g.compile(checkpointer=checkpointer)


@lru_cache
def get_graph():
    """Compiled once per process. Conversation state is checkpointed in PostgreSQL."""
    url = get_settings().database_url.replace("postgresql+psycopg://", "postgresql://")
    pool = ConnectionPool(url, max_size=10, kwargs={"autocommit": True, "row_factory": dict_row}, open=True)
    saver = PostgresSaver(pool)
    saver.setup()
    return build_graph(saver)
