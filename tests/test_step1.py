from text2sql.graph import build_text2sql_graph

app = build_text2sql_graph()

# Test: SQL Query execution starting directly at table retrieval
res = app.invoke({"user_query": "Show me top 5 users by revenue", "retry_count": 0})
print("Result is_sql_intent:", res.get("is_sql_intent"))
print("Retrieved Tables:", res.get("retrieved_tables"))
print("Query Plan:", res.get("query_plan"))

