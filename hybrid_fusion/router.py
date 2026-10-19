from hybrid_fusion.state import MasterState

def route_after_classification(state: MasterState) -> str:
    """
    Routes from classification node:
    - If intent is "CHAT" -> bypass ingestion entirely, route straight to "chat_node"
    - Otherwise ("SQL", "RAG", "HYBRID") -> route to "master_ingestion"
    """
    intent = (state.get("query_type") or state.get("route_intent") or "CHAT").upper()
    if intent == "CHAT":
        return "chat_node"
    return "master_ingestion"

def route_after_ingestion(state: MasterState) -> str:
    """
    Routes from ingestion to the respective execution branch based on classified intent:
    - "SQL" -> "sql_branch"
    - "RAG" -> "rag_branch"
    - "HYBRID" -> "hybrid_branch"
    - Otherwise -> "chat_node"
    """
    intent = (state.get("query_type") or state.get("route_intent") or "CHAT").upper()
    if intent == "SQL":
        return "sql_branch"
    elif intent == "RAG":
        return "rag_branch"
    elif intent == "HYBRID":
        return "hybrid_branch"
    else:
        return "chat_node"

# Backward compatibility alias
def route_master_intent(state: MasterState) -> str:
    """
    Routes execution to the appropriate branch based on intent classification.
    """
    return route_after_ingestion(state)
