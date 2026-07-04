import re
from services.llm.ollama_service import get_ollama_response
from services.text2sql.generation.prompt_builder import build_schema_context
from services.text2sql.execution.validator import validate_sql, validate_literals

DEBUG = False


def generate_sql(user_query, table_registry):

    schema_context = build_schema_context(table_registry)

    prompt = f"""\
You are a Text2SQL engine. Output ONLY a single executable DuckDB SQL statement.

Strict rules:
- Return ONLY the SQL statement. Nothing else.
- No explanations. No notes. No comments. No markdown. No ```sql blocks.
- Use ONLY the exact table name(s) shown in the schema.
- Use ONLY the exact column names shown in the schema.
- For any WHERE or HAVING filter on a categorical column, copy the value
  EXACTLY as it appears under ALLOWED VALUES. Do not abbreviate, paraphrase,
  or invent values that are not listed.
- Do not add any text after the final semicolon.

Schema:
{schema_context}

Question:
{user_query}

SQL:"""

    raw = get_ollama_response(prompt)
    sql = clean_sql(raw)
    sql = validate_sql(sql)
    sql, literal_warnings = validate_literals(sql, table_registry)

    if DEBUG:
        for w in literal_warnings:
            print(f"[validate_literals] {w}")

    return sql, literal_warnings


def generate_sql_strict(user_query: str, table_registry) -> tuple[str, list[str]]:
    """
    Retry variant with a more directive prompt.
    Called only when generate_sql fails on the first attempt.
    """
    schema_context = build_schema_context(table_registry)
    table_names    = [t.table_name for t in table_registry.list_tables()]

    prompt = f"""\
You failed to produce valid SQL on the previous attempt.
This is your final attempt. Follow every rule exactly.

OUTPUT FORMAT: one raw SQL SELECT statement — nothing else.
NO markdown. NO backticks. NO explanations. NO comments. NO prose.

Available tables (use ONLY these names, spelled exactly):
{chr(10).join(f'  - {n}' for n in table_names)}

Schema:
{schema_context}

Question:
{user_query}

SQL:"""

    raw = get_ollama_response(prompt)
    sql = clean_sql(raw)
    sql = validate_sql(sql)
    sql, literal_warnings = validate_literals(sql, table_registry)
    return sql, literal_warnings


# ─ SQL_START pattern: lines that begin a valid SQL statement
_SQL_START = re.compile(
    r"^\s*(SELECT|WITH|INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|EXPLAIN)\b",
    re.IGNORECASE,
)
# Lines that are clearly prose / LLM commentary after the SQL
_PROSE_START = re.compile(
    r"^\s*(Note|This|The|Here|Please|I |In |As |To |--)",
    re.IGNORECASE,
)


def clean_sql(sql_text: str) -> str:
    """
    Extract the first complete SQL statement from LLM output.

    Strategy:
    1. Strip markdown fences.
    2. Find the first line that starts a SQL keyword.
    3. Collect lines until we hit a semicolon or a prose line.
    4. Return the extracted block, stripped.
    """
    # Step 1: strip markdown fences and leading/trailing whitespace
    text = sql_text.strip()
    text = re.sub(r"```sql", "", text, flags=re.IGNORECASE)
    text = re.sub(r"```", "", text)
    text = text.strip()

    lines = text.splitlines()

    # Step 2: find the first SQL-starting line
    start_idx = None
    for i, line in enumerate(lines):
        if _SQL_START.match(line):
            start_idx = i
            break

    # No SQL keyword found — return stripped text and let validator catch it
    if start_idx is None:
        return text.strip()

    # Step 3: collect lines until semicolon or prose intrusion
    collected = []
    for line in lines[start_idx:]:
        # Stop at prose lines that appear after SQL has started
        if collected and _PROSE_START.match(line):
            break
        collected.append(line)
        # Stop after the statement-terminating semicolon
        if line.rstrip().endswith(";"):
            break

    result = "\n".join(collected).strip()
    # Remove trailing semicolon — DuckDB accepts both forms; keeping it is fine
    # but some drivers choke on it, so we normalise to no trailing semicolon
    return result.rstrip(";" ).strip()