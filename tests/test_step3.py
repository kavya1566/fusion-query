from text2sql.graph import build_text2sql_graph

def run_step3_test():
    app = build_text2sql_graph()
    prompt = "Show me the top 5 users by revenue"
    print(f"--- Running Step 3 Test Query: '{prompt}' ---")
    
    result = app.invoke({"user_query": prompt, "retry_count": 0})
    
    print("\n[Execution Summary]")
    print(f"  Total Retries Used: {result.get('retry_count')}")
    print(f"  Validation Error Status: {result.get('sql_error')}")
    print(f"  Final Validated SQL:\n{result.get('generated_sql')}")
    print(f"  Response Output:\n{result.get('final_response')}")
    
    assert result.get("sql_error") is None, "Validation failed: SQL should have passed validation!"
    assert result.get("generated_sql"), "Generated SQL should not be empty!"
    print("\n[SUCCESS] STEP 3 VERIFICATION SUCCESSFUL!")

if __name__ == "__main__":
    run_step3_test()
