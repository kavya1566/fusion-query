from langgraph.graph import StateGraph, START, END
from hybrid_fusion.state import MasterState
from hybrid_fusion.nodes import (
    classify_query_node,
    master_classifier_node,
    master_ingestion_node,
    sql_branch_node,
    rag_branch_node,
    hybrid_branch_node,
    chat_node,
    fusion_synthesizer_node
)
from hybrid_fusion.router import (
    route_after_classification,
    route_after_ingestion,
    route_master_intent
)

def build_master_fusion_graph():
    """
    Assembles and compiles the StateGraph for the Master Hybrid Orchestration Layer.
    Execution starts with query classification.
    If intent is CHAT, ingestion is bypassed entirely.
    Otherwise, ingestion retrieves or builds cached session stores before branching.
    """
    workflow = StateGraph(MasterState)

    # Register Nodes
    workflow.add_node("classify_query", classify_query_node)
    workflow.add_node("master_ingestion", master_ingestion_node)
    workflow.add_node("sql_branch", sql_branch_node)
    workflow.add_node("rag_branch", rag_branch_node)
    workflow.add_node("hybrid_branch", hybrid_branch_node)
    workflow.add_node("chat_node", chat_node)
    workflow.add_node("fusion_synthesizer", fusion_synthesizer_node)

    # 1. Base Entry Edge: Start at classify_query (before ingestion)
    workflow.add_edge(START, "classify_query")

    # 2. Conditional Routing after Classification:
    # - "CHAT" -> bypass ingestion straight to "chat_node"
    # - "SQL", "RAG", "HYBRID" -> proceed to "master_ingestion"
    workflow.add_conditional_edges(
        "classify_query",
        route_after_classification,
        {
            "master_ingestion": "master_ingestion",
            "chat_node": "chat_node"
        }
    )

    # 3. Conditional Routing after Ingestion:
    # - "SQL" -> "sql_branch"
    # - "RAG" -> "rag_branch"
    # - "HYBRID" -> "hybrid_branch"
    # - "chat_node" -> "chat_node"
    workflow.add_conditional_edges(
        "master_ingestion",
        route_after_ingestion,
        {
            "sql_branch": "sql_branch",
            "rag_branch": "rag_branch",
            "hybrid_branch": "hybrid_branch",
            "chat_node": "chat_node"
        }
    )

    # 4. Branch to Synthesizer Edges
    workflow.add_edge("sql_branch", "fusion_synthesizer")
    workflow.add_edge("rag_branch", "fusion_synthesizer")
    workflow.add_edge("hybrid_branch", "fusion_synthesizer")
    workflow.add_edge("chat_node", "fusion_synthesizer")
    workflow.add_edge("fusion_synthesizer", END)

    return workflow.compile()
