import time

from services.query.routing.classifier import classify_route

from services.query.models.query_models import (
    QueryRequest,
    QueryRoute,
)

from services.query.executors.text2sql_executor import Text2SQLExecutor
from services.query.executors.rag_executor import RAGExecutor
from services.query.executors.hybrid_executor import HybridExecutor

from utils.observability import record_execution, add_log

# singleton executors
_text2sql_executor = Text2SQLExecutor()
_rag_executor      = RAGExecutor()
_hybrid_executor   = HybridExecutor()


# ─────────────────────────────────────────────
# Router Node
# ─────────────────────────────────────────────

def router_node(state):
    return {
        **state,
        "route":          classify_route(state["query"]),
        "workflow_start": time.perf_counter(),  # graph-level wall clock starts here
        "graph_metadata": {},
    }


# ─────────────────────────────────────────────
# Executor Nodes  (pure business logic — no observability)
# ─────────────────────────────────────────────

def text2sql_node(state):
    response = _text2sql_executor.execute(
        QueryRequest(query=state["query"]),
        state["table_registry"],
    )
    return {**state, "response": response}


def rag_node(state):
    response = _rag_executor.execute(
        QueryRequest(query=state["query"])
    )
    return {**state, "response": response}


def hybrid_node(state):
    response = _hybrid_executor.execute(
        QueryRequest(query=state["query"]),
        state["table_registry"],
    )
    return {**state, "response": response}


# ─────────────────────────────────────────────
# Monitoring Node  (graph-level observability — no business logic)
# ─────────────────────────────────────────────

def monitoring_node(state):
    response       = state["response"]
    route          = state["route"].value
    query          = state["query"]
    workflow_start = state.get("workflow_start", time.perf_counter())

    latency_ms    = round((time.perf_counter() - workflow_start) * 1000)
    status        = "error" if (response.error and not response.answer) else "success"
    retry_count   = sum(t.metadata.get("retry_count",   0)     for t in response.trace)
    fallback_used = any(t.metadata.get("fallback_used", False)  for t in response.trace)

    record_execution(
        query            = query,
        route            = route,
        latency_ms       = latency_ms,
        status           = status,
        generated_sql    = response.generated_sql,
        retrieved_chunks = response.retrieved_context,
        answer           = response.answer,
        retry_count      = retry_count,
        fallback_used    = fallback_used,
    )

    if response.error:
        add_log("ERROR", f"Workflow failed [{route}] — {response.error}")
    else:
        add_log("INFO",  f"Workflow completed [{route}] — {latency_ms}ms")

    return {
        **state,
        "graph_metadata": {
            "latency_ms":    latency_ms,
            "status":        status,
            "retry_count":   retry_count,
            "fallback_used": fallback_used,
        },
    }


# ─────────────────────────────────────────────
# Conditional Router
# ─────────────────────────────────────────────

def route_selector(state):
    route = state["route"]
    if route == QueryRoute.TEXT2SQL:
        return "text2sql"
    if route == QueryRoute.RAG:
        return "rag"
    if route == QueryRoute.HYBRID:
        return "hybrid"
    raise ValueError(f"Unsupported route: {route}")