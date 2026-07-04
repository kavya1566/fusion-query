import re
from difflib import get_close_matches

FORBIDDEN_KEYWORDS = ["DROP", "DELETE", "UPDATE", "INSERT", "ALTER", "TRUNCATE", "CREATE"]

# Matches single-quoted string literals in SQL: 'some value'
_LITERAL_RE = re.compile(r"'([^']*)'")


def validate_sql(sql_query: str) -> str:
    """Reject destructive SQL keywords."""
    sql_upper = sql_query.upper()
    for keyword in FORBIDDEN_KEYWORDS:
        if keyword in sql_upper:
            raise ValueError(f"Unsafe SQL detected: {keyword}")
    return sql_query


def validate_literals(sql: str, table_registry) -> tuple[str, list[str]]:
    """
    Inspect every string literal in the SQL against the categorical sample
    values stored in the registry.

    For each literal:
      - If it exactly matches a known sample value  → keep.
      - If a close match exists (cutoff 0.6)        → replace and log warning.
      - If no close match                           → log warning, keep as-is
        (let DuckDB surface the empty result rather than silently wrong repair).

    Returns
    -------
    corrected_sql : str
        SQL with hallucinated literals replaced where a safe correction exists.
    warnings : list[str]
        Human-readable descriptions of every substitution or unresolved literal.
    """
    # Build a flat map: column_name (lower) → set of known string values
    # across all registered tables.
    known: dict[str, set[str]] = {}
    for entry in table_registry.tables.values():
        schema = entry["schema"]
        df     = entry["dataframe"]
        for col in schema.columns:
            if col.semantic_role in ("categorical_dimension", "binary_label"):
                if col.name in df.columns:
                    values = (
                        df[col.name]
                        .dropna()
                        .astype(str)
                        .unique()
                        .tolist()
                    )
                    known.setdefault(col.name.lower(), set()).update(values)

    if not known:
        return sql, []

    # Flatten all known values into one pool for cross-column fuzzy matching.
    # This handles cases where the LLM uses the right value but wrong column.
    all_values: list[str] = sorted({v for vs in known.values() for v in vs})

    warnings: list[str] = []
    corrected = sql

    for match in _LITERAL_RE.finditer(sql):
        literal = match.group(1)          # the text inside the quotes

        # Check if this literal exists in any known column's value set
        if any(literal in vs for vs in known.values()):
            continue                       # exact match — nothing to do

        # Fuzzy match against all known values
        close = get_close_matches(literal, all_values, n=1, cutoff=0.6)

        if close:
            replacement = close[0]
            warnings.append(
                f"Literal '{literal}' not found in schema — "
                f"replaced with '{replacement}' (fuzzy match)"
            )
            # Replace only this specific occurrence (first match)
            corrected = corrected.replace(f"'{literal}'", f"'{replacement}'", 1)
        else:
            warnings.append(
                f"Literal '{literal}' not found in schema and no close match — "
                f"kept as-is (may return empty results)"
            )

    return corrected, warnings