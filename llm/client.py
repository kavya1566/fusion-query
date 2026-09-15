import logging
from typing import List, Tuple, Optional
import ollama

from config.settings import OLLAMA_MODEL, OLLAMA_BASE_URL, LLM_MAX_RETRIES

logger = logging.getLogger(__name__)


def add_log(level: str, message: str) -> None:
    """Standardized logger helper for LLM transport."""
    lvl = level.upper()
    if lvl in ("WARN", "WARNING"):
        logger.warning(message)
    elif lvl in ("ERR", "ERROR"):
        logger.error(message)
    elif lvl == "DEBUG":
        logger.debug(message)
    else:
        logger.info(message)


# ── Client ────────────────────────────────────────────────────
# Single reusable client instance.
_client = ollama.Client(host=OLLAMA_BASE_URL)


# ── Transport ─────────────────────────────────────────────────

def get_ollama_response(prompt: str) -> str:
    """
    Send a single-turn prompt to Ollama and return the response text.

    Retries up to LLM_MAX_RETRIES times on any transient exception.
    Each failed attempt is logged. The final exception is re-raised if
    all attempts are exhausted.
    """
    last_exc: Optional[Exception] = None

    for attempt in range(1, LLM_MAX_RETRIES + 1):
        try:
            response = _client.chat(
                model=OLLAMA_MODEL,
                messages=[{"role": "user", "content": prompt}],
            )
            return response["message"]["content"]
        except Exception as exc:
            last_exc = exc
            if attempt < LLM_MAX_RETRIES:
                add_log("WARN", f"LLM call failed (attempt {attempt}) — retrying. {exc}")

    add_log("ERROR", f"LLM call failed after {LLM_MAX_RETRIES} attempts — {last_exc}")
    if last_exc is not None:
        raise last_exc
    raise RuntimeError(f"LLM call failed after {LLM_MAX_RETRIES} attempts without an exception.")


# ── RAG answer generation ─────────────────────────────────────

def generate_answer(
    question: str,
    retrieved_chunks: List[Tuple[str, str]],
) -> str:
    """
    Generate a grounded answer from retrieved document chunks.

    Parameters
    ----------
    question         : user question
    retrieved_chunks : list of (source_filename, chunk_text) tuples,
                       ordered by relevance score descending
    """
    if not retrieved_chunks:
        return "Information not found in uploaded documents."

    source_blocks = ""
    for i, (source, text) in enumerate(retrieved_chunks, start=1):
        source_blocks += f"[{i}] Source: {source}\n{text.strip()}\n\n"

    prompt = f"""\
You are a precise document assistant. Answer the question using ONLY the \
source passages provided below.

Rules:
1. Base every claim on a specific passage. After each claim, cite its \
source number in brackets, e.g. [1].
2. If the passages do not contain enough information to answer, respond \
with exactly: "The uploaded documents do not contain information about this topic."
3. Do not infer, extrapolate, or use knowledge outside the passages.
4. Be concise — prefer 2 to 4 sentences. Do not pad the answer.
5. End with a "Sources used:" line listing only the filenames you cited.

Passages:
{source_blocks.strip()}

Question: {question}

Answer:"""

    return get_ollama_response(prompt)


# ── Hybrid orchestration answer generation ────────────────────

def generate_orchestrated_answer(
    question: str,
    sql_answer: str,
    rag_answer: str,
    df_summary: str,
    retrieved_chunks: List[Tuple[str, str]],
) -> str:
    """
    Synthesise a single coherent answer from both Text2SQL and RAG outputs.

    Parameters
    ----------
    question         : original user question
    sql_answer       : NL summary derived from the SQL result dataframe
    rag_answer       : answer produced by the RAG pipeline
    df_summary       : compact string representation of the SQL result table
    retrieved_chunks : list of (source_filename, chunk_text) tuples
    """
    context_snippets = (
        "\n\n".join(text for _, text in retrieved_chunks)
        if retrieved_chunks
        else "None"
    )

    prompt = f"""\
You are a hybrid AI analyst that combines structured database results with document knowledge.

You have been given:
1. A user question
2. An answer derived from SQL query execution over structured data
3. A summary of the SQL result table
4. An answer derived from retrieved document context
5. The raw retrieved document snippets

Your task:
- Synthesise ONE clear, accurate, final answer.
- Prefer SQL results for numeric facts, counts, aggregations, and tabular comparisons.
- Prefer document context for narrative explanations, definitions, and qualitative insights.
- If both sources agree, state the finding confidently.
- If sources disagree or contradict, acknowledge the discrepancy honestly.
- Do NOT invent facts not present in either source.
- Do NOT repeat raw SQL or chunk text verbatim unless it is the clearest way to answer.
- Be concise. Prefer 2–4 sentences unless the question demands more.

---

User Question:
{question}

SQL-derived Answer:
{sql_answer if sql_answer else "Not available."}

SQL Result Table Summary:
{df_summary if df_summary else "Not available."}

Document-derived Answer:
{rag_answer if rag_answer else "Not available."}

Retrieved Document Snippets:
{context_snippets}

---

Final synthesised answer:"""

    return get_ollama_response(prompt)
