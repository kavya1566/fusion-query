from typing import TypedDict, List, Optional, Any

class MasterState(TypedDict):
    # Inputs & Session Control
    user_query: str
    session_id: str
    sql_files: List[str]
    rag_files: List[str]
    
    # Classification & Ingestion Artifacts
    route_intent: Optional[str]  # "SQL", "RAG", "HYBRID", "CHAT"
    sql_database: Optional[Any]
    vectorstore: Optional[Any]
    
    # Branch Outputs
    sql_output: Optional[str]
    rag_output: Optional[str]
    generated_sql: Optional[str]
    sql_raw_result: Optional[str]
    retrieved_chunks: Optional[List[str]]
    
    # Pipeline Response
    final_response: Optional[str]
