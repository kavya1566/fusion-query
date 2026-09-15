from text2sql.state import SQLState

def route_intent(state: SQLState) -> str:
    """Routes to 'query_planner' if SQL intent is detected, otherwise routes to 'exit'."""
    if state.get("is_sql_intent"):
        return "query_planner"
    return "exit"

def route_sql_validation(state: SQLState) -> str:
    """Routes to query_executor if valid, back to query_planner if invalid and retries remain, else exit."""
    if state.get("sql_error") is None:
        return "query_executor"
    
    # Check retry limit guardrail
    if state.get("retry_count", 0) < 3:
        print(f"\n[Validation Loop] SQL error detected. Retrying (Attempt {state.get('retry_count', 0)}/3)...")
        return "query_planner"
        
    print("\n[Validation Loop] Exceeded maximum retries (3). Exiting pipeline.")
    return "exit"

def route_response_validation(state: SQLState) -> str:
    """Routes to response_generator if valid, back to query_planner if invalid and retries remain, else exit."""
    if state.get("response_error") is None:
        return "response_generator"
        
    if state.get("retry_count", 0) < 3:
        print(f"\n[Response Validation Loop] Error detected: {state.get('response_error')}. Retrying (Attempt {state.get('retry_count', 0)}/3)...")
        return "query_planner"
        
    print("\n[Response Validation Loop] Exceeded maximum retries (3). Exiting pipeline.")
    return "exit"
