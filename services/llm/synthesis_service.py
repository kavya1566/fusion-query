"""
services/llm/synthesis_service.py

Hybrid answer synthesis.

Takes structured SQL artifacts and unstructured RAG artifacts,
chooses a synthesis strategy based on which legs succeeded,
and produces a single coherent final answer.
"""

from services.llm.ollama_service import get_ollama_response


def synthesize(
    question:          str,
    sql_success:       bool,
    sql_answer:        str,
    sql:               str,
    df_summary:        str,
    rag_success:       bool,
    rag_answer:        str,
    retrieved_context: list[tuple[str, str]],
) -> str:
    """
    Four-case graceful degradation:

    Case A  sql_success + rag_success  → full synthesis prompt
    Case B  sql_success only           → SQL-only answer
    Case C  rag_success only           → RAG-only answer
    Case D  neither                    → informative failure message
    """

    # ── Case D ────────────────────────────────────────────────
    if not sql_success and not rag_success:
        return (
            "Both the SQL and document retrieval pipelines failed for this query. "
            "Please verify that your data sources are loaded and try again."
        )

    # ── Case B ────────────────────────────────────────────────
    if sql_success and not rag_success:
        return sql_answer or "The SQL query executed successfully but returned no results."

    # ── Case C ────────────────────────────────────────────────
    if rag_success and not sql_success:
        return rag_answer or "Documents were retrieved but the language model returned no answer."

    # ── Case A — full synthesis ───────────────────────────────
    source_lines = "\n".join(
        f"  - {src}" for src in sorted({src for src, _ in retrieved_context})
    ) or "  - None"

    context_blocks = ""
    for i, (src, text) in enumerate(retrieved_context, start=1):
        context_blocks += f"[{i}] {src}\n{text.strip()}\n\n"

    prompt = f"""\
You are a data intelligence assistant that combines database query results \
with document knowledge to answer user questions.

=== SQL QUERY EXECUTED ===
{sql or "Not available."}

=== SQL RESULT TABLE (authoritative structured data) ===
{df_summary}

=== DOCUMENT INSIGHTS ===
{rag_answer or "Not available."}

=== RETRIEVED DOCUMENT PASSAGES ===
{context_blocks.strip() or "None"}

=== DOCUMENT SOURCES ===
{source_lines}

=== USER QUESTION ===
{question}

=== CRITICAL RULES ===

1. Any fact involving counts, rankings, comparisons, totals, percentages, \
"most", "least", or "top N" MUST come exclusively from the SQL Result Table above. \
Read the table values directly. Do not paraphrase or estimate.

2. Never infer numerical facts, rankings, or counts from document text. \
If the document says one thing and the SQL table says another, the SQL table is correct.

3. If the SQL Result Table contains the answer, you MUST use it. \
Ignoring the SQL table is not permitted.

4. Use document information ONLY for explanations, background, definitions, \
and qualitative context that the SQL table does not provide.

5. If SQL is unavailable, state that explicitly before answering from documents.

6. If documents are unavailable, answer using SQL data only.

7. Do not hallucinate values. Every number in your answer must appear \
in the SQL Result Table or be a direct calculation from it.

8. Be concise: 2 to 5 sentences. End with a "Sources:" line listing \
only the document filenames you cited (omit if no documents were used).

=== FINAL ANSWER ==="""

    return get_ollama_response(prompt)
