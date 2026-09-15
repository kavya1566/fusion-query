from langgraph.graph import StateGraph, START, END
from rag.state import RAGState
from rag.nodes import (
    make_document_retriever_node,
    document_grader_node,
    query_rewriter_node,
    rag_generator_node
)
from rag.router import route_relevance

def build_rag_graph(vectorstore):
    """Assembles and compiles the StateGraph for the Agentic RAG Module."""
    workflow = StateGraph(RAGState)

    # Register Nodes
    retriever_node = make_document_retriever_node(vectorstore)
    workflow.add_node("document_retriever", retriever_node)
    workflow.add_node("document_grader", document_grader_node)
    workflow.add_node("query_rewriter", query_rewriter_node)
    workflow.add_node("rag_generator", rag_generator_node)

    # Fixed Edges
    workflow.add_edge(START, "document_retriever")
    workflow.add_edge("document_retriever", "document_grader")
    workflow.add_edge("query_rewriter", "document_retriever")  # Feedback loop back to retriever!
    workflow.add_edge("rag_generator", END)

    # Conditional Router Edge
    workflow.add_conditional_edges(
        "document_grader",
        route_relevance,
        {
            "rag_generator": "rag_generator",
            "query_rewriter": "query_rewriter"
        }
    )

    return workflow.compile()
