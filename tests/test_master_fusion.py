import os
import pandas as pd
from hybrid_fusion.graph import build_master_fusion_graph

def run_master_fusion_test():
    print("--- Creating Mock Data Files ---")
    csv_path = "sample_sales.csv"
    df = pd.DataFrame([
        {"sale_id": 101, "item_name": "Laptop Pro", "sales_amount": 2400.0, "category": "Electronics"},
        {"sale_id": 102, "item_name": "Smartphone X", "sales_amount": 1600.0, "category": "Electronics"},
        {"sale_id": 103, "item_name": "Wireless Headphones", "sales_amount": 300.0, "category": "Accessories"},
    ])
    df.to_csv(csv_path, index=False)
    print(f"Created {csv_path}")

    doc_path = "sample_policy.txt"
    policy_content = (
        "Company Return & Refund Policy 2024:\n"
        "1. Electronics: Customers can return electronics (laptops, smartphones, tablets) "
        "within 30 days of purchase for a full refund.\n"
        "2. Accessories: Headphones, chargers, and cables can be returned within 14 days if unopened."
    )
    with open(doc_path, "w", encoding="utf-8") as f:
        f.write(policy_content)
    print(f"Created {doc_path}")

    app = build_master_fusion_graph()
    session_id = "master_fusion_test_session"

    try:
        # Test Query 1: SQL Intent
        q1 = "What are the total sales for Electronics?"
        print(f"\n============================================================")
        print(f"TEST 1 (SQL Query): '{q1}'")
        print(f"============================================================")
        res1 = app.invoke({
            "user_query": q1,
            "session_id": session_id,
            "sql_files": [csv_path],
            "rag_files": [doc_path]
        })
        print(f"Classified Intent: {res1.get('route_intent')}")
        print(f"Final Response:\n{res1.get('final_response')}")
        assert res1.get("final_response"), "Test 1 response should not be empty!"

        # Test Query 2: RAG Intent
        q2 = "What is the return window for electronics?"
        print(f"\n============================================================")
        print(f"TEST 2 (RAG Query): '{q2}'")
        print(f"============================================================")
        res2 = app.invoke({
            "user_query": q2,
            "session_id": session_id,
            "sql_files": [csv_path],
            "rag_files": [doc_path]
        })
        print(f"Classified Intent: {res2.get('route_intent')}")
        print(f"Final Response:\n{res2.get('final_response')}")
        assert res2.get("final_response"), "Test 2 response should not be empty!"

        # Test Query 3: HYBRID Intent
        q3 = "Show me total sales for Electronics and tell me the return policy for them."
        print(f"\n============================================================")
        print(f"TEST 3 (HYBRID Query): '{q3}'")
        print(f"============================================================")
        res3 = app.invoke({
            "user_query": q3,
            "session_id": session_id,
            "sql_files": [csv_path],
            "rag_files": [doc_path]
        })
        print(f"Classified Intent: {res3.get('route_intent')}")
        print(f"SQL Output: {res3.get('sql_output')}")
        print(f"RAG Output: {res3.get('rag_output')}")
        print(f"Final Synthesised Response:\n{res3.get('final_response')}")
        assert res3.get("final_response"), "Test 3 response should not be empty!"

        print("\n[SUCCESS] MASTER HYBRID FUSION VERIFICATION SUCCESSFUL!")

    finally:
        if os.path.exists(csv_path):
            os.remove(csv_path)
        if os.path.exists(doc_path):
            os.remove(doc_path)

if __name__ == "__main__":
    run_master_fusion_test()
