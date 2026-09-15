from typing import TypedDict, List, Optional, Any

class RAGState(TypedDict):
    # Inputs & Pipeline Controls
    user_query: str
    original_query: str
    session_id: str
    retry_count: int
    
    # Retrieval & Relevance Artifacts
    retrieved_docs: List[Any]
    is_relevant: bool
    
    # Error Handling & Final Output
    error_msg: Optional[str]
    final_response: Optional[str]
