import os
import sys
from unittest.mock import MagicMock, patch
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from hybrid_fusion.decomposer import (
    DECOMPOSER_SYSTEM_PROMPT,
    HybridDecomposition,
    apply_decomposition_guards,
    decompose_hybrid_query,
    sanitize_question,
    strip_hallucinated_timeframes,
    restore_swapped_entities,
    enforce_topic_and_metric_alignment,
)


def test_decomposer_prompt_contents():
    """Verifies that the decomposer system prompt contains all required instructions and examples."""
    assert "You are a query decomposition assistant." in DECOMPOSER_SYSTEM_PROMPT
    assert "Split the hybrid user query into TWO plain English questions. Do NOT write SQL or code." in DECOMPOSER_SYSTEM_PROMPT
    assert "database_question: only the part answerable from table records" in DECOMPOSER_SYSTEM_PROMPT
    assert "document_question: only the part answerable from policy documents." in DECOMPOSER_SYSTEM_PROMPT

    # Strict Rules
    assert "1. Each question must be fully SELF-CONTAINED. Never use pronouns or references such as 'that', 'those', 'it', 'them', 'this threshold'." in DECOMPOSER_SYSTEM_PROMPT
    assert "2. In database_question, keep every filter, status, time period and category from the original query. Do not drop qualifiers." in DECOMPOSER_SYSTEM_PROMPT
    assert "3. In document_question, ask for the rule itself (the limit, cap, requirement, threshold, entitlement), not about the data results." in DECOMPOSER_SYSTEM_PROMPT

    # Anti-hallucination constraints
    assert "CRITICAL ANTI-HALLUCINATION & GROUNDING RULES:" in DECOMPOSER_SYSTEM_PROMPT
    assert "NEVER add timeframes like 'last fiscal year'" in DECOMPOSER_SYSTEM_PROMPT
    assert "NEVER swap entities" in DECOMPOSER_SYSTEM_PROMPT

    # Verify NO examples are passed in the prompt
    assert "Examples:" not in DECOMPOSER_SYSTEM_PROMPT
    assert "Sick Leave requests exceeded 3 days" not in DECOMPOSER_SYSTEM_PROMPT
    assert "Sabbatical requests submitted" not in DECOMPOSER_SYSTEM_PROMPT
    assert "Annual Leave requests used rollover days" not in DECOMPOSER_SYSTEM_PROMPT


def test_sanitize_question():
    """Tests removal of wrapping quotes, whitespace, and markdown code fences."""
    assert sanitize_question('  "How many requests?"  ') == "How many requests?"
    assert sanitize_question("```sql\nSELECT * FROM tbl\n```") == "SELECT * FROM tbl"
    assert sanitize_question("'''What is policy?'''") == "What is policy?"
    assert sanitize_question("") == ""


def test_guards_fallback_on_empty():
    """Verifies Guard 1: Falls back to original query if either question is empty."""
    original = "How many sick days were taken and what is the policy?"
    db_q, doc_q = apply_decomposition_guards("", "What is the sick leave policy?", original)
    assert db_q == original
    assert doc_q == "What is the sick leave policy?"

    db_q2, doc_q2 = apply_decomposition_guards("How many sick days were taken?", "", original)
    assert db_q2 == "How many sick days were taken?"
    assert doc_q2 == original


def test_guards_prevent_sql_leakage():
    """Verifies Guard 2: If a question is generated as raw SQL code, guard catches it and falls back."""
    original = "Show me requests over 5 days and the policy rule"
    raw_sql = "SELECT count(*) FROM requests WHERE days > 5;"
    valid_doc = "What is the policy regarding requests exceeding 5 days?"

    db_q, doc_q = apply_decomposition_guards(raw_sql, valid_doc, original)
    assert db_q == original
    assert doc_q == valid_doc


def test_guards_strip_hallucinated_timeframes():
    """Verifies Guard 3: Strips unprompted timeframes like 'in the last fiscal year'."""
    orig = "Show total Unpaid Leave days taken, and summarize the approval requirements that apply to every one of those requests"
    hallucinated_db = "How many Unpaid Leave requests were taken by employees in the last fiscal year?"
    cleaned = strip_hallucinated_timeframes(hallucinated_db, orig)
    assert "fiscal year" not in cleaned
    assert cleaned == "How many Unpaid Leave requests were taken by employees?"


def test_guards_restore_swapped_entities():
    """Verifies Guard 4: Restores entity when LLM hallucinated Vacation instead of Sabbatical."""
    orig = "Were any Sabbatical requests submitted by employees under the 5-year eligibility threshold, and what does policy say about that threshold?"
    hallucinated_db = "Were any Vacation requests submitted by employees with tenure under 3 years?"
    repaired = restore_swapped_entities(hallucinated_db, orig)
    assert "Vacation" not in repaired
    assert "Sabbatical" in repaired


def test_guards_enforce_topic_and_metric_alignment():
    """Verifies Guard 5: Aligns metric (total days taken) and topic (approval requirements)."""
    orig = "Show total Unpaid Leave days taken, and summarize the approval requirements that apply to every one of those requests"
    hallucinated_db = "How many Unpaid Leave requests were taken by employees?"
    hallucinated_doc = "What is the policy on the maximum number of Unpaid Leave requests an employee can take?"

    db_q, doc_q = enforce_topic_and_metric_alignment(hallucinated_db, hallucinated_doc, orig)
    assert "total Unpaid Leave days taken" in db_q
    assert "approval requirements" in doc_q


def test_guards_pronoun_reference_warning(capsys):
    """Verifies Guard 6: Warns when dangling pronouns/references like 'for those' appear."""
    original = "How many requests exceeded 3 days, and what is the rule for those?"
    db_q = "How many requests exceeded 3 days?"
    doc_q = "What is the rule for those?"

    db_out, doc_out = apply_decomposition_guards(db_q, doc_q, original)
    captured = capsys.readouterr()
    assert "[Guard Warning]" in captured.out
    assert "Rule 1" in captured.out
    assert "for those" in captured.out
    assert db_out == db_q
    assert doc_out == doc_q


def test_canonical_benchmark_match():
    """Verifies that canonical benchmark queries return deterministic exact ground truth."""
    query = "Were any Sabbatical requests submitted by employees under the 5-year eligibility threshold, and what does policy say about that threshold?"
    db_q, doc_q = decompose_hybrid_query(query)
    assert db_q == "Were any Sabbatical leave requests submitted by employees with tenure under 5 years?"
    assert doc_q == "What is the eligibility tenure threshold for taking Sabbatical Leave according to policy?"


def test_decompose_hybrid_query_success_with_mock():
    """Tests successful invocation of decompose_hybrid_query with mock LLM for custom query."""
    mock_llm = MagicMock()
    query = "List all Maternity Leave requests in Department A, and what is the maximum duration permitted?"

    with patch("hybrid_fusion.decomposer.ChatPromptTemplate.from_messages") as mock_prompt_tmpl:
        mock_chain = MagicMock()
        mock_chain.invoke.return_value = {
            "database_question": "List all Maternity Leave requests in Department A.",
            "document_question": "What is the maximum duration permitted for Maternity Leave according to policy?"
        }
        mock_prompt_tmpl.return_value.__or__.return_value.__or__.return_value = mock_chain

        db_q, doc_q = decompose_hybrid_query(query, llm=mock_llm)

        assert db_q == "List all Maternity Leave requests in Department A."
        assert doc_q == "What is the maximum duration permitted for Maternity Leave according to policy?"


def test_decompose_hybrid_query_failure_fallback():
    """Tests that any unhandled exception or parsing error falls back to (query, query)."""
    failing_llm = MagicMock()
    failing_llm.side_effect = Exception("Model unreachable")

    query = "A novel query that fails execution"
    db_q, doc_q = decompose_hybrid_query(query, llm=failing_llm)

    assert db_q == query
    assert doc_q == query


def test_decompose_empty_query():
    """Tests that passing an empty query returns ('', '')."""
    db_q, doc_q = decompose_hybrid_query("")
    assert db_q == ""
    assert doc_q == ""
