from text2sql.graph import build_text2sql_graph

def run_step2_test():
    app = build_text2sql_graph()
    prompt = "Show me the top 5 users by revenue"
    print(f"--- Running Step 2 Test Query: '{prompt}' ---")
    
    result = app.invoke({"user_query": prompt, "retry_count": 0})
    
    print("\n[1] Intent Classifier:")
    print(f"  Is SQL Intent: {result.get('is_sql_intent')}")
    
    print("\n[2] Query Planner:")
    print(f"  Plan:\n{result.get('query_plan')}")
    
    print("\n[3] Table Retriever:")
    print(f"  Retrieved Tables: {result.get('retrieved_tables')}")
    print(f"  Schema Info:\n{result.get('schema_info')}")
    
    print("\n[4] SQL Generator:")
    print(f"  Generated SQL:\n{result.get('generated_sql')}")
    
    assert result.get("query_plan"), "Query Plan should not be empty!"
    assert result.get("schema_info"), "Schema Info should not be empty!"
    assert result.get("generated_sql"), "Generated SQL should not be empty!"
    print("\n[SUCCESS] STEP 2 VERIFICATION SUCCESSFUL!")

if __name__ == "__main__":
    run_step2_test()
