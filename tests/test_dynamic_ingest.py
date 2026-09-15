import os
import pandas as pd
from ingestion.dynamic_sql_ingest import create_dynamic_duckdb
from ingestion.dynamic_rag_ingest import create_dynamic_vectorstore

def run_test():
    print("--- Creating Mock Test Files ---")
    # 1. Mock CSV file (sample_sales.csv)
    csv_file = "sample_sales.csv"
    df = pd.DataFrame([
        {"sale_id": 101, "item_name": "Laptop Pro", "sales_amount": 2400.0, "category": "Electronics"},
        {"sale_id": 102, "item_name": "Smartphone X", "sales_amount": 1600.0, "category": "Electronics"},
        {"sale_id": 103, "item_name": "Wireless Headphones", "sales_amount": 300.0, "category": "Accessories"},
    ])
    df.to_csv(csv_file, index=False)
    print(f"Created {csv_file}")

    # 2. Mock text file (sample_policy.txt)
    txt_file = "sample_policy.txt"
    doc_content = (
        "Company Return Policy:\n"
        "Customers can return electronics within 30 days of purchase for a full refund.\n"
        "Accessories can be returned within 14 days if unopened."
    )
    with open(txt_file, "w", encoding="utf-8") as f:
        f.write(doc_content)
    print(f"Created {txt_file}")

    print("\n--- Testing Dynamic DuckDB SQL Ingestion ---")
    sql_db = create_dynamic_duckdb([csv_file])
    usable_tables = sql_db.get_usable_table_names()
    print("Usable Tables:", usable_tables)
    table_info = sql_db.get_table_info()
    print("Table Schema Info:\n", table_info)

    query_res = sql_db.run("SELECT item_name, sales_amount FROM sample_sales WHERE sales_amount > 1000;")
    print("Executed DuckDB SELECT Query Result:\n", query_res)

    assert "sample_sales" in usable_tables, "Expected sample_sales table in DuckDB SQL DB!"

    print("\n--- Testing Dynamic RAG Ingestion ---")
    vectorstore = create_dynamic_vectorstore([txt_file], session_id="duckdb_rag_session")
    results = vectorstore.similarity_search("return policy electronics", k=1)
    print("Vector Search Result:")
    for doc in results:
        print("  Chunk Content:", doc.page_content)
        print("  Metadata:", doc.metadata)

    assert len(results) > 0, "Vector store search should return matching document chunks!"

    # Clean up mock test files
    if os.path.exists(csv_file):
        os.remove(csv_file)
    if os.path.exists(txt_file):
        os.remove(txt_file)

    print("\n[SUCCESS] DUCKDB DYNAMIC INGESTION VERIFICATION SUCCESSFUL!")

if __name__ == "__main__":
    run_test()
