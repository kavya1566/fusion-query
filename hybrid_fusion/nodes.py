import os
from typing import Literal
from pydantic import BaseModel, Field
try:
    from langchain_ollama import ChatOllama
except ImportError:
    from langchain_community.chat_models import ChatOllama

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from hybrid_fusion.state import MasterState
from ingestion.dynamic_sql_ingest import create_dynamic_duckdb
from ingestion.dynamic_rag_ingest import create_dynamic_vectorstore
from text2sql.graph import build_text2sql_graph
from text2sql.retriever import retriever_instance
from rag.graph import build_rag_graph

OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")

llm_text = ChatOllama(model=OLLAMA_MODEL, temperature=0)
llm_json = ChatOllama(model=OLLAMA_MODEL, temperature=0, format="json")

class MasterIntent(BaseModel):
    intent: Literal["SQL", "RAG", "HYBRID", "CHAT"] = Field(
        description="SQL for database facts/aggregations, RAG for qualitative document text search, HYBRID for requests combining database facts and document policies, CHAT for general conversational requests."
    )

intent_parser = JsonOutputParser(pydantic_object=MasterIntent)

def master_ingestion_node(state: MasterState) -> dict:
    """Dynamically ingests user-uploaded files into DuckDB (SQL) and Qdrant (RAG)."""
    session_id = state.get("session_id", "default_session")
    sql_files = state.get("sql_files", [])
    rag_files = state.get("rag_files", [])
    
    sql_db = None
    if sql_files:
        sql_db = create_dynamic_duckdb(sql_files)
        # Update retriever_instance database reference so text2sql uses DuckDB
        retriever_instance.db = sql_db
        
    vectorstore = None
    if rag_files:
        vectorstore = create_dynamic_vectorstore(rag_files, session_id=session_id)
        
    return {
        "sql_database": sql_db,
        "vectorstore": vectorstore
    }

def master_classifier_node(state: MasterState) -> dict:
    """Classifies user_query intent into SQL, RAG, HYBRID, or CHAT."""
    prompt = ChatPromptTemplate.from_template(
        "You are a master intent classification assistant.\n"
        "Analyze the user query and classify it into exactly one of these intents:\n"
        "- SQL: Asks for numeric calculations, structured data aggregations, counts, prices, or table listings.\n"
        "- RAG: Asks for qualitative explanations, text summaries, policies, descriptions, or document rules.\n"
        "- HYBRID: Asks for BOTH database calculations/table facts AND document explanations/policies.\n"
        "- CHAT: General conversational greeting or non-data questions.\n\n"
        "User Query: '{user_query}'\n\n"
        "{format_instructions}"
    )
    chain = prompt | llm_json | intent_parser
    try:
        res = chain.invoke({
            "user_query": state["user_query"],
            "format_instructions": intent_parser.get_format_instructions()
        })
        intent = res.get("intent", "CHAT").upper()
    except Exception as exc:
        print(f"[Warning] Master Intent Classifier Error: {exc}")
        intent = "CHAT"
        
    print(f"[Master Classifier] Classified intent: '{intent}'")
    return {"route_intent": intent}

def sql_branch_node(state: MasterState) -> dict:
    """Executes Text-to-SQL pipeline over DuckDB database."""
    print("\n--- Executing SQL Branch ---")
    sql_app = build_text2sql_graph()
    res = sql_app.invoke({
        "user_query": state["user_query"],
        "retry_count": 0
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
    """Executes Agentic RAG pipeline over Qdrant VectorStore."""
    print("\n--- Executing RAG Branch ---")
    vectorstore = state.get("vectorstore")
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
        "retry_count": 0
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

def hybrid_branch_node(state: MasterState) -> dict:
    """Executes BOTH SQL and RAG pipelines for hybrid queries."""
    print("\n--- Executing HYBRID Branch (SQL + RAG) ---")
    sql_res = sql_branch_node(state)
    rag_res = rag_branch_node(state)
    return {
        "sql_output": sql_res.get("sql_output"),
        "generated_sql": sql_res.get("generated_sql"),
        "sql_raw_result": sql_res.get("sql_raw_result"),
        "rag_output": rag_res.get("rag_output"),
        "retrieved_chunks": rag_res.get("retrieved_chunks", []),
    }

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
