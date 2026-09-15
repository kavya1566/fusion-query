import os
from ingestion.dynamic_rag_ingest import create_dynamic_vectorstore
from rag.graph import build_rag_graph

def run_rag_test():
    # 1. Create mock policy document
    doc_path = "sample_policy.txt"
    policy_content = (
        "Company Return & Refund Policy 2024:\n\n"
        "1. Electronics: Customers can return electronics (laptops, smartphones, tablets) "
        "within 30 days of purchase for a full refund.\n"
        "2. Accessories: Headphones, chargers, and cables can be returned within 14 days if unopened.\n"
        "3. Warranty: All products include a standard 1-year limited manufacturer warranty."
    )
    with open(doc_path, "w", encoding="utf-8") as f:
        f.write(policy_content)
    print(f"--- Created Mock Document: '{doc_path}' ---")

    try:
        # 2. Ingest document into dynamic vectorstore
        print("\n--- Ingesting Document into VectorStore ---")
        vectorstore = create_dynamic_vectorstore([doc_path], session_id="rag_test_session")

        # 3. Build RAG Graph
        app = build_rag_graph(vectorstore)

        # 4. Execute test query
        query = "What is the return window for electronics?"
        print(f"\n--- Executing RAG Pipeline for Query: '{query}' ---")
        
        result = app.invoke({
            "user_query": query,
            "original_query": query,
            "session_id": "rag_test_session",
            "retry_count": 0
        })

        print("\n[Execution Summary]")
        print(f"  Original Query: {result.get('original_query')}")
        print(f"  Final Query Used: {result.get('user_query')}")
        print(f"  Total Retries Used: {result.get('retry_count')}")
        print(f"  Relevance Status: {result.get('is_relevant')}")
        print(f"  Retrieved Chunks Count: {len(result.get('retrieved_docs', []))}")
        print(f"  Final RAG Response:\n{result.get('final_response')}")

        assert result.get("is_relevant") is True, "Document should be evaluated as relevant!"
        assert result.get("retrieved_docs"), "Retrieved docs should not be empty!"
        assert result.get("final_response"), "Final RAG response should not be empty!"
        print("\n[SUCCESS] RAG MODULE VERIFICATION SUCCESSFUL!")

    finally:
        if os.path.exists(doc_path):
            os.remove(doc_path)

if __name__ == "__main__":
    run_rag_test()
