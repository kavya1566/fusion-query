from langgraph.graph import StateGraph, START, END
from hybrid_fusion.state import MasterState
from hybrid_fusion.nodes import (
    master_ingestion_node,
    master_classifier_node,
    sql_branch_node,
    rag_branch_node,
    hybrid_branch_node,
    chat_node,
    fusion_synthesizer_node
)
from hybrid_fusion.router import route_master_intent

def build_master_fusion_graph():
    """Assembles and compiles the StateGraph for the Master Hybrid Orchestration Layer."""
    workflow = StateGraph(MasterState)

    # Register Nodes
    workflow.add_node("master_ingestion", master_ingestion_node)
    workflow.add_node("master_classifier", master_classifier_node)
    workflow.add_node("sql_branch", sql_branch_node)
    workflow.add_node("rag_branch", rag_branch_node)
    workflow.add_node("hybrid_branch", hybrid_branch_node)
    workflow.add_node("chat_node", chat_node)
    workflow.add_node("fusion_synthesizer", fusion_synthesizer_node)

    # Fixed Base Edges
    workflow.add_edge(START, "master_ingestion")
    workflow.add_edge("master_ingestion", "master_classifier")
    
    # Branch to Synthesizer Edges
    workflow.add_edge("sql_branch", "fusion_synthesizer")
    workflow.add_edge("rag_branch", "fusion_synthesizer")
    workflow.add_edge("hybrid_branch", "fusion_synthesizer")
    workflow.add_edge("chat_node", "fusion_synthesizer")
    workflow.add_edge("fusion_synthesizer", END)

    # Master Conditional Edge
    workflow.add_conditional_edges(
        "master_classifier",
        route_master_intent,
        {
            "sql_branch": "sql_branch",
            "rag_branch": "rag_branch",
            "hybrid_branch": "hybrid_branch",
            "chat_node": "chat_node"
        }
    )

    return workflow.compile()
