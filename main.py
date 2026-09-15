import argparse
import sys
from hybrid_fusion.graph import build_master_fusion_graph

def main():
    parser = argparse.ArgumentParser(description="Master Hybrid AI Platform CLI")
    parser.add_argument("--query", "-q", type=str, default=None, help="User query text (prompts interactively if omitted)")
    parser.add_argument("--sql-files", nargs="*", default=[], help="List of CSV file paths for SQL ingestion")
    parser.add_argument("--rag-files", nargs="*", default=[], help="List of PDF/text file paths for RAG ingestion")
    parser.add_argument("--session-id", type=str, default="cli_session", help="Session ID for vector store context")

    args = parser.parse_args()

    user_query = args.query
    if not user_query:
        print("\n=== Hybrid Fusion AI Interactive CLI ===")
        user_query = input("Enter your query: ").strip()
        if not user_query:
            print("No query provided. Exiting.")
            sys.exit(0)

    print(f"\n=== Hybrid AI Platform Invocation ===")
    print(f"Query: {user_query}")
    if args.sql_files:
        print(f"SQL Files: {args.sql_files}")
    if args.rag_files:
        print(f"RAG Files: {args.rag_files}")

    app = build_master_fusion_graph()
    
    result = app.invoke({
        "user_query": user_query,
        "session_id": args.session_id,
        "sql_files": args.sql_files,
        "rag_files": args.rag_files
    })

    print(f"\n--- Result Summary ---")
    print(f"Classified Intent: {result.get('route_intent')}")
    print(f"\nFinal Response:\n{result.get('final_response')}")

if __name__ == "__main__":
    main()
