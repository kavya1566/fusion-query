from hybrid_fusion.state import MasterState

def route_master_intent(state: MasterState) -> str:
    """
    Routes execution to the appropriate branch based on intent classification:
    - "SQL" -> "sql_branch"
    - "RAG" -> "rag_branch"
    - "HYBRID" -> "hybrid_branch"
    - Otherwise -> "chat_node"
    """
    intent = state.get("route_intent", "CHAT").upper()
    if intent == "SQL":
        return "sql_branch"
    elif intent == "RAG":
        return "rag_branch"
    elif intent == "HYBRID":
        return "hybrid_branch"
    else:
        return "chat_node"
