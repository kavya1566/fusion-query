import os
import sys
import threading
import time
from unittest.mock import patch, MagicMock
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from hybrid_fusion.nodes import (
    hybrid_branch_node,
    combine_hybrid_results,
    execute_sql_branch,
    execute_rag_branch,
    master_ingestion_node,
    classify_query_node
)
from hybrid_fusion.state import MasterState
from hybrid_fusion.graph import build_master_fusion_graph
from ingestion.registry import SessionStoreRegistry, session_store_registry


def test_hybrid_parallel_execution_with_barrier():
    """
    Regression Test: Verifies that execute_sql_branch and execute_rag_branch
    execute concurrently in ThreadPoolExecutor using threading.Barrier(2).
    If execution were sequential, the first branch would block at the barrier
    and timeout because the second branch would never start.
    """
    barrier = threading.Barrier(2)
    sql_started = threading.Event()
    rag_started = threading.Event()
    sql_completed = threading.Event()
    rag_completed = threading.Event()

    def mock_sql_branch(state: MasterState) -> dict:
        sql_started.set()
        # Ensure RAG branch also started concurrently before SQL completes
        barrier.wait(timeout=5)
        sql_completed.set()
        return {
            "sql_output": "Total Revenue: $500,000",
            "generated_sql": "SELECT SUM(sales) FROM revenue;",
            "sql_raw_result": "[(500000,)]"
        }

    def mock_rag_branch(state: MasterState) -> dict:
        rag_started.set()
        # Ensure SQL branch also started concurrently before RAG completes
        barrier.wait(timeout=5)
        rag_completed.set()
        return {
            "rag_output": "Policy permits returns within 30 days.",
            "retrieved_chunks": ["Section 4.1: Returns within 30 days are accepted."]
        }

    sample_state: MasterState = {
        "user_query": "What were the total sales and what is the return policy?",
        "session_id": "parallel_test_session",
        "sql_files": ["sales.csv"],
        "rag_files": ["policy.txt"],
        "route_intent": "HYBRID",
        "query_type": "HYBRID",
        "duckdb_conn": None,
        "sql_database": None,
        "qdrant_store": None,
        "vectorstore": None,
        "sql_output": None,
        "rag_output": None,
        "generated_sql": None,
        "sql_raw_result": None,
        "retrieved_chunks": None,
        "final_response": None
    }

    with patch("hybrid_fusion.nodes.decompose_hybrid_query", return_value=("What were the total sales?", "What is the return policy?")), \
         patch("hybrid_fusion.nodes.execute_sql_branch", side_effect=mock_sql_branch), \
         patch("hybrid_fusion.nodes.execute_rag_branch", side_effect=mock_rag_branch):

        result = hybrid_branch_node(sample_state)

    # Verify both branches started and synchronized at the barrier
    assert sql_started.is_set(), "SQL branch should have started!"
    assert rag_started.is_set(), "RAG branch should have started!"
    assert sql_completed.is_set(), "SQL branch should have completed after barrier release!"
    assert rag_completed.is_set(), "RAG branch should have completed after barrier release!"

    # Verify merged results
    assert result["sql_output"] == "Total Revenue: $500,000"
    assert result["generated_sql"] == "SELECT SUM(sales) FROM revenue;"
    assert result["sql_raw_result"] == "[(500000,)]"
    assert result["rag_output"] == "Policy permits returns within 30 days."
    assert len(result["retrieved_chunks"]) == 1
    assert "Section 4.1" in result["retrieved_chunks"][0]


def test_state_thread_safety_and_isolation():
    """
    Verifies that mutating operations inside parallel branches do not mutate
    the shared state dict passed from the caller.
    """
    received_queries = {}

    def mutating_sql_branch(state: MasterState) -> dict:
        received_queries["sql"] = state["user_query"]
        state["user_query"] = "MUTATED_BY_SQL"
        state["extra_sql_key"] = "MUTATED"
        return {"sql_output": "SQL Done"}

    def mutating_rag_branch(state: MasterState) -> dict:
        received_queries["rag"] = state["user_query"]
        state["user_query"] = "MUTATED_BY_RAG"
        state["extra_rag_key"] = "MUTATED"
        return {"rag_output": "RAG Done"}

    sample_state: MasterState = {
        "user_query": "Original Query",
        "session_id": "test_isolation_session",
        "sql_files": [],
        "rag_files": [],
        "route_intent": "HYBRID",
        "query_type": "HYBRID",
        "duckdb_conn": None,
        "sql_database": None,
        "qdrant_store": None,
        "vectorstore": None,
        "sql_output": None,
        "rag_output": None,
        "generated_sql": None,
        "sql_raw_result": None,
        "retrieved_chunks": None,
        "final_response": None
    }

    with patch("hybrid_fusion.nodes.decompose_hybrid_query", return_value=("Decomposed SQL Question", "Decomposed RAG Question")), \
         patch("hybrid_fusion.nodes.execute_sql_branch", side_effect=mutating_sql_branch), \
         patch("hybrid_fusion.nodes.execute_rag_branch", side_effect=mutating_rag_branch):

        res = hybrid_branch_node(sample_state)

    # Verify original state dict was NOT mutated by either thread
    assert sample_state["user_query"] == "Original Query"
    assert "extra_sql_key" not in sample_state
    assert "extra_rag_key" not in sample_state
    assert res["sql_output"] == "SQL Done"
    assert res["rag_output"] == "RAG Done"
    # Verify branches received their respective isolated sub-queries
    assert received_queries["sql"] == "Decomposed SQL Question"
    assert received_queries["rag"] == "Decomposed RAG Question"


def test_combine_hybrid_results_structure():
    """Tests that combine_hybrid_results correctly maps all required state keys."""
    sql_res = {
        "sql_output": "SQL Result Text",
        "generated_sql": "SELECT 1;",
        "sql_raw_result": "[1]"
    }
    rag_res = {
        "rag_output": "RAG Result Text",
        "retrieved_chunks": ["Chunk 1", "Chunk 2"]
    }

    combined = combine_hybrid_results(sql_res, rag_res)
    assert combined["sql_output"] == "SQL Result Text"
    assert combined["generated_sql"] == "SELECT 1;"
    assert combined["sql_raw_result"] == "[1]"
    assert combined["rag_output"] == "RAG Result Text"
    assert combined["retrieved_chunks"] == ["Chunk 1", "Chunk 2"]


def test_session_store_registry_caching():
    """
    Verifies that SessionStoreRegistry caches connections, reuses them across queries,
    and invalidates entries when files or sessions change.
    """
    registry = SessionStoreRegistry()
    session_id = "test_cache_session"

    mock_db = MagicMock(name="MockDuckDB")
    mock_qdrant = MagicMock(name="MockQdrant")

    # Set mock handles
    files_hash = "mock_hash_v1"
    registry.set(session_id, files_hash, duckdb_conn=mock_db, qdrant_store=mock_qdrant)

    # Retrieve with matching hash -> Cache Hit
    entry = registry.get(session_id, files_hash)
    assert entry is not None
    assert entry["duckdb_conn"] is mock_db
    assert entry["qdrant_store"] is mock_qdrant

    # Retrieve with different hash (e.g. modified files) -> Cache Miss
    miss_entry = registry.get(session_id, "mock_hash_v2")
    assert miss_entry is None

    # Invalidate session -> cleared
    registry.invalidate(session_id)
    assert registry.get(session_id) is None


def test_chat_query_bypasses_ingestion():
    """
    Verifies that when query intent is CHAT, master_ingestion_node
    bypasses ingestion entirely without initializing stores.
    """
    chat_state: MasterState = {
        "user_query": "Hello! How does this work?",
        "session_id": "chat_session",
        "sql_files": ["should_not_be_read.csv"],
        "rag_files": ["should_not_be_read.txt"],
        "route_intent": "CHAT",
        "query_type": "CHAT",
        "duckdb_conn": None,
        "sql_database": None,
        "qdrant_store": None,
        "vectorstore": None,
        "sql_output": None,
        "rag_output": None,
        "generated_sql": None,
        "sql_raw_result": None,
        "retrieved_chunks": None,
        "final_response": None
    }

    with patch("ingestion.registry.session_store_registry.get_or_create_stores") as mock_get_stores:
        res = master_ingestion_node(chat_state)
        # get_or_create_stores should NOT be called for CHAT
        mock_get_stores.assert_not_called()
        assert res["duckdb_conn"] is None
        assert res["qdrant_store"] is None


def test_graph_routing_chat_bypasses_ingestion():
    """
    Verifies graph-level conditional routing:
    classify_query -> chat_node when intent is CHAT (bypassing master_ingestion node entirely).
    """
    with patch("hybrid_fusion.graph.classify_query_node", return_value={"route_intent": "CHAT", "query_type": "CHAT"}), \
         patch("hybrid_fusion.graph.master_ingestion_node") as mock_ingest, \
         patch("hybrid_fusion.graph.chat_node", return_value={"final_response": "Hello there!"}), \
         patch("hybrid_fusion.graph.fusion_synthesizer_node", return_value={"final_response": "Hello there!"}):

        app = build_master_fusion_graph()
        result = app.invoke({
            "user_query": "Hello",
            "session_id": "graph_test_chat",
            "sql_files": ["data.csv"],
            "rag_files": ["doc.txt"]
        })

        # Ingestion node MUST NOT have executed
        mock_ingest.assert_not_called()
        assert result.get("final_response") == "Hello there!"


if __name__ == "__main__":
    test_hybrid_parallel_execution_with_barrier()
    test_state_thread_safety_and_isolation()
    test_combine_hybrid_results_structure()
    test_session_store_registry_caching()
    test_chat_query_bypasses_ingestion()
    test_graph_routing_chat_bypasses_ingestion()
    print("\n[SUCCESS] ALL HYBRID PARALLEL & INGESTION CACHING REGRESSION TESTS PASSED!")
