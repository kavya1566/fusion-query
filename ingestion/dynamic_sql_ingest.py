import os
import re
from sqlalchemy import create_engine, text
from sqlalchemy.pool import StaticPool
from langchain_community.utilities import SQLDatabase

def _clean_table_name(file_path: str) -> str:
    base = os.path.splitext(os.path.basename(file_path))[0]
    cleaned = re.sub(r"[^a-zA-Z0-9_]", "_", base).lower()
    if not cleaned or cleaned[0].isdigit():
        cleaned = "tbl_" + cleaned
    return cleaned

def create_dynamic_duckdb(file_paths: list[str]) -> SQLDatabase:
    """
    Ingests CSV files into an in-memory DuckDB database using DuckDB's native read_csv_auto()
    and returns a LangChain SQLDatabase instance. Uses StaticPool so connection handles
    are shared across worker threads in parallel executions.
    """
    engine = create_engine(
        "duckdb:///:memory:",
        echo=False,
        poolclass=StaticPool
    )

    with engine.begin() as conn:
        for path in file_paths:
            if not os.path.exists(path):
                print(f"[Warning] File not found for DuckDB SQL ingestion: {path}")
                continue
            
            table_name = _clean_table_name(path)
            normalized_path = os.path.abspath(path).replace("\\", "/").replace("'", "''")
            try:
                conn.execute(text(f"CREATE TABLE {table_name} AS SELECT * FROM read_csv_auto('{normalized_path}');"))
                print(f"[DuckDB Dynamic Ingest] Ingested table '{table_name}' from {path}")
            except Exception as exc:
                print(f"[Error] Failed to ingest {path} into DuckDB table '{table_name}': {exc}")

    return SQLDatabase(engine)

# Backward compatibility alias
create_dynamic_sql_db = create_dynamic_duckdb
