from text2sql.graph import build_text2sql_graph

def run_step4_test():
    app = build_text2sql_graph()
    prompt = "Show me the top 5 users by revenue"
    print(f"--- Running Step 4 End-to-End Test Query: '{prompt}' ---")
    
    result = app.invoke({"user_query": prompt, "retry_count": 0})
    
    print("\n[Execution Summary]")
    print(f"  Is SQL Intent: {result.get('is_sql_intent')}")
    print(f"  Total Retries Used: {result.get('retry_count')}")
    print(f"  Retrieved Tables: {result.get('retrieved_tables')}")
    print(f"  Validated SQL Query:\n{result.get('generated_sql')}")
    print(f"  Database Query Result:\n{result.get('query_result')}")
    print(f"  Final Natural Language Response:\n{result.get('final_response')}")
    
    assert result.get("is_sql_intent") is True, "Expected is_sql_intent to be True"
    assert result.get("generated_sql"), "Generated SQL should not be empty!"
    assert result.get("query_result"), "Query Result should not be empty!"
    assert result.get("final_response"), "Final response should not be empty!"
    print("\n[SUCCESS] STEP 4 END-TO-END VERIFICATION SUCCESSFUL!")

if __name__ == "__main__":
    run_step4_test()
