from typing import TypedDict, List, Optional, Any

class SQLState(TypedDict):
    # Inputs & Pipeline Controls
    user_query: str
    is_sql_intent: Optional[bool]
    retry_count: int
    duckdb_conn: Optional[Any]
    sql_database: Optional[Any]
    db: Optional[Any]
    
    # Execution Artifacts
    query_plan: Optional[str]
    retrieved_tables: List[str]
    schema_info: Optional[str]
    generated_sql: Optional[str]
    
    # Error & Validation Results
    sql_error: Optional[str]
    query_result: Optional[Any]
    execution_error: Optional[str]
    response_error: Optional[str]
    
    # Final Pipeline Output
    final_response: Optional[str]
