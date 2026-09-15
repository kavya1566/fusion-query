from text2sql.graph import build_text2sql_graph

app = build_text2sql_graph()

# Test 1: Non-SQL Prompt
res1 = app.invoke({"user_query": "What is the capital of France?", "retry_count": 0})
print("Test 1 Result:", res1.get("is_sql_intent"), "-> Output:", res1.get("final_response"))

# Test 2: SQL Prompt
res2 = app.invoke({"user_query": "Show me top 5 users by revenue", "retry_count": 0})
print("Test 2 Result:", res2.get("is_sql_intent"), "-> Output:", res2.get("query_plan"))
