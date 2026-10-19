import os
import sys
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from hybrid_fusion.nodes import disambiguate_compound_intent, CLASSIFIER_SYSTEM_PROMPT


def test_classifier_prompt_is_zero_shot_and_domain_agnostic():
    """Verifies that the classifier prompt contains zero examples and zero dataset-specific terms."""
    # Zero examples check
    assert "Examples:" not in CLASSIFIER_SYSTEM_PROMPT
    assert "Example:" not in CLASSIFIER_SYSTEM_PROMPT
    assert "Query:" not in CLASSIFIER_SYSTEM_PROMPT

    # Zero dataset-specific terms check
    forbidden_terms = ["leave", "sabbatical", "vacation", "sick", "annual", "employee", "sales", "revenue"]
    for term in forbidden_terms:
        assert term not in CLASSIFIER_SYSTEM_PROMPT.lower(), f"Found dataset-specific term '{term}' in prompt!"


def test_disambiguate_compound_intent():
    """Verifies disambiguation of compound queries combining database counts with policy/rule limits."""
    # The user's exact problematic query
    q1 = "How many Annual Leave requests used rollover days, and what's the maximum rollover allowed before forfeiture?"
    assert disambiguate_compound_intent(q1, "SQL") == "HYBRID"

    # Sick leave query
    q2 = "How many Sick Leave requests exceeded 3 days, and what documentation does policy require for those?"
    assert disambiguate_compound_intent(q2, "SQL") == "HYBRID"

    # Sabbatical query
    q3 = "Were any Sabbatical requests submitted by employees under the 5-year eligibility threshold, and what does policy say about that threshold?"
    assert disambiguate_compound_intent(q3, "SQL") == "HYBRID"

    # Pure SQL query (should remain SQL)
    q4 = "How many total requests were submitted in Department A?"
    assert disambiguate_compound_intent(q4, "SQL") == "SQL"

    # Pure RAG query (should remain RAG)
    q5 = "What is the policy for medical documentation?"
    assert disambiguate_compound_intent(q5, "RAG") == "RAG"

    # Chat query (should remain CHAT)
    q6 = "Hello, can you help me?"
    assert disambiguate_compound_intent(q6, "CHAT") == "CHAT"
