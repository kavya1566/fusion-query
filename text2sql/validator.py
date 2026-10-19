import re
from typing import Tuple, Optional
import sqlglot
from sqlglot import exp

def validate_sql(sql_query: str, schema_info: str, dialect: str = "duckdb") -> Tuple[bool, Optional[str]]:
    """Validates SQL syntax and checks if referenced tables exist in schema_info."""
    if not sql_query or not sql_query.strip():
        return False, "Generated SQL is empty."

    # 1. Syntax Parsing with sqlglot
    try:
        parsed = sqlglot.parse_one(sql_query, read=dialect)
    except Exception as e:
        return False, f"SQL Syntax Error: {str(e)}"

    # 2. Extract defined tables from DDL in schema_info (handling optional quotes)
    defined_tables = set(re.findall(r"CREATE TABLE\s+[\"`]?(\w+)[\"`]?", schema_info, re.IGNORECASE))

    # 3. Extract referenced tables from the generated SQL query
    referenced_tables = {
        table.name.lower() for table in parsed.find_all(exp.Table) if table.name
    }

    # 4. Cross-reference tables
    missing_tables = [t for t in referenced_tables if t not in {dt.lower() for dt in defined_tables}]
    if missing_tables:
        return False, f"Schema Mismatch Error: Query references non-existent tables: {missing_tables}. Usable tables are: {list(defined_tables)}"

    return True, None
