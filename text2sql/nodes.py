import os
import re
from pydantic import BaseModel, Field
try:
    from langchain_ollama import ChatOllama
except ImportError:
    from langchain_community.chat_models import ChatOllama

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from text2sql.state import SQLState
from text2sql.retriever import retriever_instance
from text2sql.validator import validate_sql

OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")

llm_text = ChatOllama(model=OLLAMA_MODEL, temperature=0)
llm_json = ChatOllama(model=OLLAMA_MODEL, temperature=0, format="json")

class IntentDecision(BaseModel):
    is_sql_query: bool = Field(
        description="True if request requires querying relational DB or structured SQL data. False for general chat/conversational requests."
    )

parser = JsonOutputParser(pydantic_object=IntentDecision)

def intent_classifier_node(state: SQLState) -> dict:
    prompt = ChatPromptTemplate.from_template(
        "Analyze the following user query and determine if it requires querying a SQL database:\n"
        "User Request: '{user_query}'\n\n"
        "{format_instructions}"
    )
    chain = prompt | llm_json | parser
    try:
        decision = chain.invoke({
            "user_query": state["user_query"],
            "format_instructions": parser.get_format_instructions()
        })
        is_sql = decision.get("is_sql_query", False)
    except Exception as e:
        print(f"[Warning] Intent Classifier Error: {e}")
        is_sql = False
    return {"is_sql_intent": is_sql}

def table_retriever_node(state: SQLState) -> dict:
    schema_data = retriever_instance.get_relevant_schema(state["user_query"])
    return {
        "retrieved_tables": schema_data["retrieved_tables"],
        "schema_info": schema_data["schema_info"]
    }

def query_planner_node(state: SQLState) -> dict:
    current_retry = state.get("retry_count", 0) + 1
    
    schema_info = state.get("schema_info")
    if not schema_info:
        schema_data = retriever_instance.get_relevant_schema(state["user_query"])
        schema_info = schema_data["schema_info"]
        
    schema_context = f"\n\nAvailable Database Schema:\n{schema_info}\n"

    feedback = ""
    if state.get("sql_error") or state.get("response_error"):
        error_detail = state.get("sql_error") or state.get("response_error")
        feedback = (
            f"\n\nCRITICAL FIX REQUIRED (Attempt #{current_retry}):\n"
            f"Your previous plan generated invalid SQL: {state.get('generated_sql')}\n"
            f"Error details: {error_detail}\n"
            f"Ensure you ONLY use existing tables and column names defined in the schema above."
        )

    prompt = ChatPromptTemplate.from_template(
        "You are a SQL Architect. Create a logical step-by-step execution plan to answer any database or structured data questions in this user query: '{user_query}'.{schema_context}{feedback}\n"
        "Focus strictly on metrics, aggregations, or facts stored in the relational database schema. Ignore any non-database document or policy questions. Rely strictly on existing database schema tables and columns."
    )
    chain = prompt | llm_text
    res = chain.invoke({
        "user_query": state["user_query"],
        "schema_context": schema_context,
        "feedback": feedback
    })
    
    return {
        "query_plan": res.content,
        "schema_info": schema_info,
        "retry_count": current_retry
    }

def sql_generator_node(state: SQLState) -> dict:
    prompt = ChatPromptTemplate.from_template(
        "You are a SQL expert. Generate a single valid SQL query for SQLite based on:\n\n"
        "Plan:\n{plan}\n\n"
        "Database Schema:\n{schema}\n\n"
        "Return ONLY the executable SQL query inside a markdown code block ```sql ... ```."
    )
    chain = prompt | llm_text
    res = chain.invoke({
        "plan": state["query_plan"],
        "schema": state["schema_info"]
    })
    
    raw_content = res.content.strip()
    match = re.search(r"```sql\s*(.*?)\s*```", raw_content, re.DOTALL)
    clean_sql = match.group(1).strip() if match else raw_content.replace("```", "").strip()
    
    return {"generated_sql": clean_sql}

def sql_validator_node(state: SQLState) -> dict:
    """Validates generated SQL against syntax and schema using sqlglot."""
    is_valid, error_msg = validate_sql(
        sql_query=state.get("generated_sql", ""),
        schema_info=state.get("schema_info", ""),
        dialect="sqlite"
    )
    return {"sql_error": error_msg}

def query_executor_node(state: SQLState) -> dict:
    """Executes validated SQL against the database."""
    sql = state.get("generated_sql", "")
    try:
        query_result = retriever_instance.db.run(sql)
        print(f"[Query Executor] Result: {query_result}")
        return {
            "query_result": query_result,
            "execution_error": None
        }
    except Exception as exc:
        print(f"[Query Executor Error] {exc}")
        return {
            "query_result": None,
            "execution_error": str(exc)
        }

def response_validator_node(state: SQLState) -> dict:
    """Validates execution results for runtime errors or empty output."""
    exec_error = state.get("execution_error")
    result = state.get("query_result")
    
    if exec_error:
        error_msg = f"Database Execution Error: {exec_error}"
        print(f"[Response Validator Error] {error_msg}")
        return {"response_error": error_msg}
        
    if result is None or (isinstance(result, str) and not result.strip()) or result == "[]" or result == []:
        error_msg = "Query returned no results (empty dataset)."
        print(f"[Response Validator Warning] {error_msg}")
        return {"response_error": error_msg}
        
    print("[Response Validator Passed]")
    return {"response_error": None}

def response_generator_node(state: SQLState) -> dict:
    """Synthesizes a user-friendly natural language response from query_result."""
    prompt = ChatPromptTemplate.from_template(
        "You are a helpful data assistant. Synthesise a clear, natural language summary response to answer the user query based on the database query results below.\n\n"
        "User Query: '{user_query}'\n\n"
        "SQL Query Used: {sql}\n\n"
        "Database Result:\n{result}\n\n"
        "Final Response:"
    )
    chain = prompt | llm_text
    res = chain.invoke({
        "user_query": state["user_query"],
        "sql": state.get("generated_sql", ""),
        "result": state.get("query_result", "")
    })
    return {"final_response": res.content}

def exit_node(state: SQLState) -> dict:
    return {"final_response": state.get("final_response") or "Pipeline exited."}
