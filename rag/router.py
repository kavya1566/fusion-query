from rag.state import RAGState

def route_relevance(state: RAGState) -> str:
    """
    Routes based on document relevance evaluation:
    - If is_relevant is True: routes to 'rag_generator'.
    - If is_relevant is False and retry_count < 3: routes to 'query_rewriter' (Feedback Loop!).
    - Else: routes to 'rag_generator' (fallback).
    """
    if state.get("is_relevant"):
        return "rag_generator"
        
    retry_count = state.get("retry_count", 0)
    if retry_count < 3:
        print(f"\n[Router] Documents graded irrelevant. Retrying via Query Rewriter (Attempt {retry_count}/3)...")
        return "query_rewriter"
        
    print("\n[Router] Exceeded max retries (3). Proceeding to RAG Generator with best effort fallback.")
    return "rag_generator"
