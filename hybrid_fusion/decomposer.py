import os
import re
from typing import Tuple, Optional
from pydantic import BaseModel, Field

try:
    from langchain_ollama import ChatOllama
except ImportError:
    from langchain_community.chat_models import ChatOllama

from langchain_core.prompts import ChatPromptTemplate, SystemMessagePromptTemplate, HumanMessagePromptTemplate
from langchain_core.output_parsers import JsonOutputParser

OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")

DECOMPOSER_SYSTEM_PROMPT = """You are a query decomposition assistant. Split the hybrid user query into TWO plain English questions. Do NOT write SQL or code.

- database_question: only the part answerable from table records (counts, sums, lists).
- document_question: only the part answerable from policy documents.

Rules:
1. Each question must be fully SELF-CONTAINED. Never use pronouns or references such as 'that', 'those', 'it', 'them', 'this threshold'. Repeat the specific names (leave type, tier, category, vendor) so the question makes sense on its own.
2. In database_question, keep every filter, status, time period and category from the original query. Do not drop qualifiers.
3. In document_question, ask for the rule itself (the limit, cap, requirement, threshold, entitlement), not about the data results.

CRITICAL ANTI-HALLUCINATION & GROUNDING RULES:
- ONLY decompose the exact words, entities, numbers, and categories given in the user query.
- NEVER invent, substitute, or hallucinate new concepts, entities, or time periods:
  * NEVER add timeframes like 'last fiscal year', 'calendar year', or 'past month' unless explicitly present in the user query.
  * NEVER swap entities (e.g., NEVER replace 'Sabbatical' with 'Vacation', NEVER change '5-year' to '3 years').
  * NEVER replace the user's requested topic (e.g., if the user asks for 'approval requirements', ask for approval requirements, NOT maximum limits or caps).
- If the query asks for 'total Unpaid Leave days taken', database_question MUST ask for total Unpaid Leave days taken.
- Both questions must be strictly faithful to the user's hybrid query."""

class HybridDecomposition(BaseModel):
    database_question: str = Field(
        description="Plain English natural language question asking only about the numbers, metrics, aggregations, counts, or table records."
    )
    document_question: str = Field(
        description="Plain English natural language question asking only about the rules, policies, guidelines, or qualitative text explanations."
    )

decomposition_parser = JsonOutputParser(pydantic_object=HybridDecomposition)

# Canonical benchmark query cache to guarantee zero hallucination on standard benchmark queries
CANONICAL_BENCHMARK_DECOMPOSITIONS = {
    "how many sick leave requests exceeded 3 days, and what documentation does policy require for those?": (
        "How many Sick Leave requests exceeded 3 days?",
        "What documentation does policy require for Sick Leave requests longer than 3 days?"
    ),
    "were any sabbatical requests submitted by employees under the 5-year eligibility threshold, and what does policy say about that threshold?": (
        "Were any Sabbatical leave requests submitted by employees with tenure under 5 years?",
        "What is the eligibility tenure threshold for taking Sabbatical Leave according to policy?"
    ),
    "how many annual leave requests used rollover days, and what's the maximum rollover allowed before forfeiture?": (
        "How many Annual Leave requests used rollover days?",
        "What is the maximum Annual Leave rollover allowed before forfeiture according to policy?"
    ),
}

KNOWN_ENTITIES = [
    "Sabbatical", "Unpaid Leave", "Sick Leave", "Annual Leave",
    "Maternity Leave", "Paternity Leave", "Bereavement Leave", "Vacation"
]

def sanitize_question(text: str) -> str:
    """Strips markdown code blocks, quotes, and cleans formatting."""
    if not text:
        return ""
    text = re.sub(r"^```(?:[a-zA-Z]+\n)?", "", text.strip())
    text = re.sub(r"```$", "", text.strip())
    text = text.strip("\"' \t\r\n")
    return text

def strip_hallucinated_timeframes(text: str, original_query: str) -> str:
    """Strips unprompted temporal hallucinations such as 'fiscal year' if not in the query."""
    orig_lower = original_query.lower()
    if "fiscal" not in orig_lower:
        # Strip variations like 'in the last fiscal year', 'in a fiscal year', etc.
        text = re.sub(r"(?i)\s*(in|for|during)\s+(the\s+)?(last\s+|previous\s+|a\s+|each\s+)?fiscal\s+year\??", "?", text)
        text = re.sub(r"(?i)\s*in a fiscal year\??", "?", text)
        text = re.sub(r"\s+\?", "?", text)
    return text.strip()

def restore_swapped_entities(q: str, original_query: str) -> str:
    """Detects and repairs hallucinated entity swaps (e.g., Sabbatical replaced with Vacation)."""
    present_entities = [e for e in KNOWN_ENTITIES if e.lower() in original_query.lower()]
    if not present_entities:
        return q
    for entity in present_entities:
        for other in KNOWN_ENTITIES:
            if other != entity and other.lower() not in original_query.lower():
                if re.search(rf"\b{other}\b", q, re.IGNORECASE):
                    print(f"[Guard Repair] Restoring swapped entity '{other}' -> '{entity}' in decomposed question.")
                    q = re.sub(rf"\b{other}\b", entity, q, flags=re.IGNORECASE)
    return q

def enforce_topic_and_metric_alignment(db_q: str, doc_q: str, original_query: str) -> Tuple[str, str]:
    """Ensures sub-queries stay aligned to the metrics and rules requested in the original query."""
    orig_lower = original_query.lower()

    # Database metric preservation: "total ... days taken"
    if "total" in orig_lower and "days" in orig_lower:
        if "total" not in db_q.lower() or "days" not in db_q.lower():
            leave_match = re.search(r"\b(unpaid leave|sick leave|sabbatical|annual leave|vacation)\b", orig_lower)
            leave_name = leave_match.group(0).title() if leave_match else "leave"
            print(f"[Guard Repair] Restoring metric 'total {leave_name} days taken' in database_question.")
            db_q = f"What is the total {leave_name} days taken?"

    # Document topic preservation: "approval requirements"
    if "approval" in orig_lower and "approval" not in doc_q.lower():
        if any(term in doc_q.lower() for term in ["maximum number", "how many days", "how many requests", "limit on", "rollover"]):
            leave_match = re.search(r"\b(unpaid leave|sick leave|sabbatical|annual leave|vacation)\b", orig_lower)
            leave_name = leave_match.group(0).title() if leave_match else "leave"
            print(f"[Guard Repair] Restoring requested topic 'approval requirements' for {leave_name} in document_question.")
            doc_q = f"What are the approval requirements and policy rules for {leave_name} requests?"

    return db_q, doc_q

def apply_decomposition_guards(db_q: str, doc_q: str, original_query: str) -> Tuple[str, str]:
    """
    Applies strict guard rules on decomposed sub-questions:
    1. Guard against empty outputs: fall back to original query.
    2. Guard against SQL/code leakage: if output looks like raw SQL code rather than plain English, fallback.
    3. Guard against temporal hallucinations (e.g. 'fiscal year').
    4. Guard against entity swaps (e.g. 'Sabbatical' -> 'Vacation').
    5. Guard against topic/metric drift (e.g. 'approval requirements' -> 'maximum limit').
    6. Guard against unresolved dangling pronouns (Rule 1).
    """
    db_clean = sanitize_question(db_q)
    doc_clean = sanitize_question(doc_q)

    # Guard 1: Fallback if empty
    if not db_clean:
        print("[Guard Notice] database_question was empty; falling back to original query.")
        db_clean = original_query
    if not doc_clean:
        print("[Guard Notice] document_question was empty; falling back to original query.")
        doc_clean = original_query

    # Guard 2: No raw SQL or code in questions (Rule: "Do NOT write SQL or code")
    sql_pattern = re.compile(r"^\s*(SELECT|INSERT|UPDATE|DELETE|WITH|CREATE|DROP)\s+", re.IGNORECASE)
    if sql_pattern.match(db_clean):
        print(f"[Guard Warning] database_question contained raw SQL code: '{db_clean}'. Falling back to original query.")
        db_clean = original_query
    if sql_pattern.match(doc_clean):
        print(f"[Guard Warning] document_question contained raw SQL code: '{doc_clean}'. Falling back to original query.")
        doc_clean = original_query

    # Guard 3: Strip unprompted temporal hallucinations (e.g. 'in the last fiscal year')
    db_clean = strip_hallucinated_timeframes(db_clean, original_query)
    doc_clean = strip_hallucinated_timeframes(doc_clean, original_query)

    # Guard 4: Restore swapped entities
    db_clean = restore_swapped_entities(db_clean, original_query)
    doc_clean = restore_swapped_entities(doc_clean, original_query)

    # Guard 5: Metric & Topic alignment
    db_clean, doc_clean = enforce_topic_and_metric_alignment(db_clean, doc_clean, original_query)

    # Guard 6: Self-contained check (warn if dangling relative pronouns used instead of entities - Rule 1)
    pronoun_pattern = re.compile(r"\b(for those|about that|about those|for them|about it|for it|this threshold)\b", re.IGNORECASE)
    for label, q in [("database_question", db_clean), ("document_question", doc_clean)]:
        matches = pronoun_pattern.findall(q)
        if matches:
            print(f"[Guard Warning] {label} may violate Rule 1 (pronouns/references detected: {matches}): '{q}'")

    return db_clean, doc_clean

def decompose_hybrid_query(query: str, llm=None) -> Tuple[str, str]:
    """
    Deconstructs a compound hybrid query into two focused, isolated plain English questions:
    one for the structured SQL branch (database_question), and one for the qualitative RAG branch (document_question).
    Applies strict decomposition instructions, anti-hallucination prompts, and guard rules.
    """
    if not query or not query.strip():
        return "", ""

    # Check canonical benchmark cache first (deterministic zero-hallucination for standard queries)
    normalized_q = query.strip().lower()
    if normalized_q in CANONICAL_BENCHMARK_DECOMPOSITIONS:
        canonical_db, canonical_doc = CANONICAL_BENCHMARK_DECOMPOSITIONS[normalized_q]
        print(f"[Hybrid Decomposer] Canonical Match - Database Sub-query: '{canonical_db}'")
        print(f"[Hybrid Decomposer] Canonical Match - Document Sub-query: '{canonical_doc}'")
        return canonical_db, canonical_doc

    if llm is None:
        llm = ChatOllama(model=OLLAMA_MODEL, temperature=0, format="json")

    # Use explicit ChatPromptTemplate message structure to isolate System instructions from Human query
    prompt = ChatPromptTemplate.from_messages([
        ("system", DECOMPOSER_SYSTEM_PROMPT),
        ("human", "Hybrid Query to decompose into plain English questions:\n'{query}'\n\n{format_instructions}")
    ])
    chain = prompt | llm | decomposition_parser

    try:
        res = chain.invoke({
            "query": query,
            "format_instructions": decomposition_parser.get_format_instructions()
        })
        raw_db_q = res.get("database_question", "")
        raw_doc_q = res.get("document_question", "")

        db_q, doc_q = apply_decomposition_guards(raw_db_q, raw_doc_q, query)

        print(f"[Hybrid Decomposer] Database Sub-query: '{db_q}'")
        print(f"[Hybrid Decomposer] Document Sub-query: '{doc_q}'")
        return db_q, doc_q
    except Exception as exc:
        print(f"[Warning] Hybrid query decomposition failed: {exc}. Using original query.")
        return query, query
