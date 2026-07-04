from langgraph.graph import StateGraph, START, END

from services.query.orchestration.graph_state import QueryGraphState

from services.query.orchestration.nodes import (
    router_node,
    text2sql_node,
    rag_node,
    hybrid_node,
    monitoring_node,
    route_selector,
)


# ─────────────────────────────────────────────
# Build Graph
# ─────────────────────────────────────────────

builder = StateGraph(QueryGraphState)

# ─ Nodes ─────────────────────────────────────────────────

builder.add_node("router",     router_node)
builder.add_node("text2sql",   text2sql_node)
builder.add_node("rag",        rag_node)
builder.add_node("hybrid",     hybrid_node)
builder.add_node("monitoring", monitoring_node)

# ─ Edges ─────────────────────────────────────────────────

builder.add_edge(START, "router")

builder.add_conditional_edges(
    "router",
    route_selector,
    {
        "text2sql": "text2sql",
        "rag":      "rag",
        "hybrid":   "hybrid",
    },
)

# All executor nodes converge on monitoring before END
builder.add_edge("text2sql",   "monitoring")
builder.add_edge("rag",        "monitoring")
builder.add_edge("hybrid",     "monitoring")
builder.add_edge("monitoring", END)

# ─────────────────────────────────────────────
# Compile Graph
# ─────────────────────────────────────────────

query_graph = builder.compile()