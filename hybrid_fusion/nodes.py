import concurrent.futures
import os
from typing import Literal, Tuple
from pydantic import BaseModel, Field
try:
    from langchain_ollama import ChatOllama
except ImportError:
    from langchain_community.chat_models import ChatOllama

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from hybrid_fusion.state import MasterState
from ingestion.registry import session_store_registry
from text2sql.graph import build_text2sql_graph
from rag.graph import build_rag_graph

OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")

llm_text = ChatOllama(model=OLLAMA_MODEL, temperature=0)
llm_json = ChatOllama(model=OLLAMA_MODEL, temperature=0, format="json")

class MasterIntent(BaseModel):
    intent: Literal["SQL", "RAG", "HYBRID", "CHAT"] = Field(
        description="SQL for database facts/aggregations, RAG for qualitative document text search, HYBRID for requests combining database facts and document policies, CHAT for general conversational requests."
    )

intent_parser = JsonOutputParser(pydantic_object=MasterIntent)

from hybrid_fusion.decomposer import (
    HybridDecomposition,
    decomposition_parser,
    decompose_hybrid_query,
    apply_decomposition_guards,
    DECOMPOSER_SYSTEM_PROMPT,
)

import re

CLASSIFIER_SYSTEM_PROMPT = """You are a master intent classification assistant. Analyze the user query and classify it into exactly ONE of the following intents:

1. HYBRID (Priority for compound questions):
- Select HYBRID if the user query asks for BOTH:
  a) Structured database facts, metrics, records, counts, totals, or data calculations, AND
  b) Qualitative document rules, policies, terms, guidelines, definitions, allowances, caps, or requirements.
- IMPORTANT: When a query contains compound clauses joined by conjunctions (such as 'and', 'also', 'as well as') combining a data calculation with a policy, rule, limit, or requirement, you MUST classify it as HYBRID.
- Note: Inquiries about what is allowed, permitted, required, thresholds, or rule limits are DOCUMENT/POLICY requests. When paired with a database lookup, the intent is HYBRID.

2. SQL:
- Select SQL ONLY if the query asks purely for structured table data, records, rows, counts, sums, or numeric calculations, with NO qualitative document or policy component.

3. RAG:
- Select RAG ONLY if the query asks purely for text explanations, document policies, guidelines, rules, definitions, or procedures, with NO structured table data lookup.

4. CHAT:
- Select CHAT for general conversational greetings, small talk, or non-data interactions.

CRITICAL INSTRUCTIONS:
- Always examine the ENTIRE query, including secondary clauses after conjunctions.
- Do NOT ignore the second clause of compound queries.
- Do NOT confuse policy caps or rule limits (what is allowed or required) with SQL aggregations."""

def disambiguate_compound_intent(query: str, classified_intent: str) -> str:
    """
    Zero-shot, domain-agnostic fallback guard:
    If the query has compound conjunctions joining a database metric question with a document/rule question,
    ensure intent is HYBRID.
    """
    if classified_intent == "HYBRID":
        return "HYBRID"

    q_lower = query.lower()
    has_conjunction = bool(re.search(r"\b(and|as well as|also|along with)\b", q_lower))
    if not has_conjunction:
        return classified_intent

    has_db_indicator = bool(re.search(r"\b(how many|total|count|sum|average|records|rows|list all|show all|were any|how much)\b", q_lower))
    has_doc_indicator = bool(re.search(r"\b(policy|documentation|document|rule|rules|allowed|permitted|threshold|forfeiture|guideline|guidelines|requirement|requirements|eligibility|definition)\b", q_lower))

    if has_db_indicator and has_doc_indicator:
        print(f"[Master Classifier Guard] Disambiguated compound query from '{classified_intent}' to 'HYBRID' (detected both DB metrics and document rules).")
        return "HYBRID"

    return classified_intent

def classify_query_node(state: MasterState) -> dict:
    """Classifies user_query intent into SQL, RAG, HYBRID, or CHAT before ingestion."""
    user_query = state.get("user_query", "")
    prompt = ChatPromptTemplate.from_messages([
        ("system", CLASSIFIER_SYSTEM_PROMPT),
        ("human", "User Query: '{user_query}'\n\n{format_instructions}")
    ])
    chain = prompt | llm_json | intent_parser
    try:
        res = chain.invoke({
            "user_query": user_query,
            "format_instructions": intent_parser.get_format_instructions()
        })
        raw_intent = res.get("intent", "CHAT").upper()
    except Exception as exc:
        print(f"[Warning] Master Intent Classifier Error: {exc}")
        raw_intent = "CHAT"

    intent = disambiguate_compound_intent(user_query, raw_intent)
    print(f"[Master Classifier] Classified intent: '{intent}'")
    return {
        "route_intent": intent,
        "query_type": intent
    }

# Backward compatibility alias
master_classifier_node = classify_query_node

def master_ingestion_node(state: MasterState) -> dict:
    """Dynamically ingests or retrieves cached DuckDB (SQL) and Qdrant (RAG) stores for the session."""
    session_id = state.get("session_id", "default_session")
    sql_files = state.get("sql_files", [])
    rag_files = state.get("rag_files", [])
    intent = state.get("query_type") or state.get("route_intent")
    
    # If classified as CHAT, bypass ingestion entirely
    if intent and intent.upper() == "CHAT":
        print(f"[Master Ingestion] Query type is CHAT. Bypassing ingestion entirely for session '{session_id}'.")
        return {
            "duckdb_conn": None,
            "sql_database": None,
            "qdrant_store": None,
            "vectorstore": None
        }

    duckdb_conn, qdrant_store = session_store_registry.get_or_create_stores(
        session_id=session_id,
        sql_files=sql_files,
        rag_files=rag_files,
        intent=intent
    )
        
    return {
        "duckdb_conn": duckdb_conn,
        "sql_database": duckdb_conn,
        "qdrant_store": qdrant_store,
        "vectorstore": qdrant_store
    }

def sql_branch_node(state: MasterState) -> dict:
    """Executes Text-to-SQL pipeline over session-isolated DuckDB database."""
    print("\n--- Executing SQL Branch ---")
    duckdb_conn = state.get("duckdb_conn") or state.get("sql_database")
    sql_app = build_text2sql_graph()
    res = sql_app.invoke({
        "user_query": state["user_query"],
        "retry_count": 0,
        "duckdb_conn": duckdb_conn,
        "sql_database": duckdb_conn,
        "db": duckdb_conn,
    })
    output = res.get("final_response") or f"Executed SQL Query:\n{res.get('generated_sql')}\nResult: {res.get('query_result')}"
    
    raw_res = res.get("sql_result") if res.get("sql_result") is not None else res.get("query_result")
    sql_raw_result = str(raw_res) if raw_res is not None else None

    return {
        "sql_output": output,
        "generated_sql": res.get("generated_sql"),
        "sql_raw_result": sql_raw_result,
    }

def rag_branch_node(state: MasterState) -> dict:
    """Executes Agentic RAG pipeline over session-isolated Qdrant VectorStore."""
    print("\n--- Executing RAG Branch ---")
    vectorstore = state.get("qdrant_store") or state.get("vectorstore")
    if not vectorstore:
        return {
            "rag_output": "No document vectorstore available for RAG search.",
            "retrieved_chunks": []
        }
        
    rag_app = build_rag_graph(vectorstore)
    res = rag_app.invoke({
        "user_query": state["user_query"],
        "original_query": state["user_query"],
        "session_id": state.get("session_id", "default"),
        "retry_count": 0,
        "qdrant_store": vectorstore,
        "vectorstore": vectorstore,
    })
    
    docs = res.get("retrieved_docs") or []
    retrieved_chunks = [
        doc.page_content if hasattr(doc, "page_content") else str(doc)
        for doc in docs
    ]
    
    return {
        "rag_output": res.get("final_response"),
        "retrieved_chunks": retrieved_chunks
    }

def execute_sql_branch(state: MasterState) -> dict:
    """Executes the SQL branch with an isolated copy of state."""
    return sql_branch_node(state)

def execute_rag_branch(state: MasterState) -> dict:
    """Executes the RAG branch with an isolated copy of state."""
    return rag_branch_node(state)

def combine_hybrid_results(sql_res: dict, rag_res: dict) -> dict:
    """Combines branch outputs into a unified dictionary."""
    return {
        "sql_output": sql_res.get("sql_output"),
        "generated_sql": sql_res.get("generated_sql"),
        "sql_raw_result": sql_res.get("sql_raw_result"),
        "rag_output": rag_res.get("rag_output"),
        "retrieved_chunks": rag_res.get("retrieved_chunks", []),
    }

def hybrid_branch_node(state: MasterState) -> dict:
    """Executes BOTH SQL and RAG pipelines concurrently using a thread pool with isolated sub-queries."""
    print("\n--- Executing HYBRID Branch (SQL + RAG) Concurrently ---")
    user_query = state.get("user_query", "")

    # Fix 1: Decompose compound hybrid query so SQL and RAG branches receive focused, isolated sub-queries
    db_question, doc_question = decompose_hybrid_query(user_query)

    # Pass isolated copies of state with focused sub-queries to prevent cross-intent pollution
    sql_state = dict(state)
    sql_state["user_query"] = db_question
    
    rag_state = dict(state)
    rag_state["user_query"] = doc_question
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        sql_future = executor.submit(execute_sql_branch, sql_state)
        rag_future = executor.submit(execute_rag_branch, rag_state)
        
        sql_res = sql_future.result()
        rag_res = rag_future.result()
        
    return combine_hybrid_results(sql_res, rag_res)

def chat_node(state: MasterState) -> dict:
    """Generates a conversational chat response."""
    prompt = ChatPromptTemplate.from_template(
        "You are an AI assistant. Answer the user query clearly and conversationally:\n\n"
        "User Query: '{user_query}'\n\n"
        "Response:"
    )
    chain = prompt | llm_text
    res = chain.invoke({"user_query": state["user_query"]})
    return {"final_response": res.content}

def fusion_synthesizer_node(state: MasterState) -> dict:
    """Synthesizes final response combining findings from single or dual (SQL + RAG) execution branches."""
    sql_out = state.get("sql_output")
    rag_out = state.get("rag_output")
    query = state.get("user_query")
    intent = state.get("route_intent", "")

    if state.get("final_response"):
        return {}

    if intent == "HYBRID" or (sql_out and rag_out):
        prompt = ChatPromptTemplate.from_template(
            "You are a master hybrid AI analyst. Synthesise ONE unified, cohesive answer combining structured database results and qualitative document findings.\n\n"
            "User Question: '{query}'\n\n"
            "Structured Database Result:\n{sql_out}\n\n"
            "Document Knowledge Findings:\n{rag_out}\n\n"
            "Synthesised Unified Answer:"
        )
        chain = prompt | llm_text
        res = chain.invoke({
            "query": query,
            "sql_out": sql_out or "None",
            "rag_out": rag_out or "None"
        })
        return {"final_response": res.content}

    single_output = sql_out or rag_out or "No result generated."
    return {"final_response": single_output}
