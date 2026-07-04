import streamlit as st

from services.query.query_engine import QueryEngine
from services.query.models.query_models import QueryResponse
from utils.observability import add_log

_ROUTE_LABELS = {
    "text2sql": ("Text2SQL",        "chip-blue"),
    "rag":      ("RAG",             "chip-purple"),
    "hybrid":   ("SQL + RAG",       "chip-purple"),
}


# ─────────────────────────────────────────────────────────────
# Answer surface
# ─────────────────────────────────────────────────────────────

def _render_answer(
    answer_text: str,
    citations: list[str] | None = None,
):
    citations_html = ""
    if citations:
        links = "  ·  ".join(
            f'<span>{c}</span>' for c in citations
        )
        citations_html = (
            f'<div class="answer-citations">Sources: {links}</div>'
        )

    st.markdown(
        f"""
        <div class="answer-surface">
            <div class="answer-label">Answer</div>
            <div class="answer-text">{answer_text}</div>
            {citations_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


# ─────────────────────────────────────────────────────────────
# Result preview — SQL table only, collapsible
# ─────────────────────────────────────────────────────────────

def _render_result_table(result_df):
    if result_df is None or result_df.empty:
        return

    rows, cols = result_df.shape
    with st.expander(
        f"Result Preview  ·  {rows} row{'s' if rows != 1 else ''}, "
        f"{cols} column{'s' if cols != 1 else ''}",
        expanded=True,
    ):
        st.dataframe(
            result_df,
            use_container_width=True,
            hide_index=True,
        )


# ─────────────────────────────────────────────────────────────
# Details zone — SQL, context, trace
# ─────────────────────────────────────────────────────────────

def _render_details(response: QueryResponse):
    route = response.route.value

    st.markdown('<div class="details-zone">', unsafe_allow_html=True)

    # Generated SQL
    if response.generated_sql and route in ("text2sql", "hybrid"):
        with st.expander("Generated SQL"):
            st.code(response.generated_sql, language="sql")

    # Retrieved context
    if response.retrieved_context and route in ("rag", "hybrid"):
        with st.expander("Retrieved Context"):
            for source, snippet in response.retrieved_context:
                st.markdown(
                    f'<div class="evidence-block">{snippet}'
                    f'<div class="evidence-source">{source}</div></div>',
                    unsafe_allow_html=True,
                )

    # Execution trace
    with st.expander("Execution Trace"):
        st.json([t.model_dump() for t in response.trace])

    st.markdown('</div>', unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────
# Main workspace
# ─────────────────────────────────────────────────────────────

def render_workspace():

    # Header
    st.markdown(
        '<div class="ws-header">'
        '<span class="ws-title">FusionQuery</span>'
        '<span class="ws-subtitle">Unified Text2SQL + RAG Platform</span>'
        '</div>',
        unsafe_allow_html=True,
    )

    # Session guard
    if "table_registry" not in st.session_state:
        from services.text2sql.onboarding.registry import TableRegistry
        st.session_state.table_registry = TableRegistry()

    table_registry = st.session_state.table_registry

    # Query engine
    engine = QueryEngine(table_registry=table_registry)

    # Query bar
    q_col, btn_col = st.columns([6, 1])

    with q_col:
        query = st.text_area(
            "query",
            placeholder='Ask anything across your databases and documents…',
            height=68,
            label_visibility="collapsed",
            key="query_input",
        )

    with btn_col:
        run = st.button("Ask →", use_container_width=True)

    if run and query.strip():
        st.session_state["ws_ran"]    = True
        st.session_state["ws_query"]  = query.strip()
        st.session_state["ws_result"] = None

    if not st.session_state.get("ws_ran", False):
        st.markdown(
            """
            <div class="empty-state">
                <div class="empty-state-title">Start by asking a question.</div>
                <div class="empty-state-body">
                    FusionQuery automatically decides whether your request should use
                    SQL, semantic retrieval, or a hybrid workflow.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    # Execute
    current_query = st.session_state["ws_query"]

    if (
        st.session_state.get("ws_result") is None
        or st.session_state.get("ws_last_query") != current_query
    ):
        response = engine.run(current_query)

        # Observability is handled inside the LangGraph monitoring node.
        # workspace.py only surfaces errors that the UI needs to display.
        if response.error:
            add_log("ERROR", f"Query failed — {response.error}")

        st.session_state["ws_result"]     = response
        st.session_state["ws_last_query"] = current_query

    res: QueryResponse = st.session_state["ws_result"]

    # Error states
    if res.error and not res.answer:
        st.error(f"Execution failed: {res.error}")
        return

    if res.error and res.answer:
        st.warning(f"Partial result — {res.error}")

    # Route badge
    route = res.route.value
    badge_label, badge_cls = _ROUTE_LABELS[route]

    st.markdown(
        f'<div class="routing-badge">'
        f'<span class="dot"></span>'
        f'{badge_label}'
        f'</div>',
        unsafe_allow_html=True,
    )

    # Answer — natural language only, no table rows
    _render_answer(
        res.answer,
        citations=res.citations or [],
    )

    # Result table — the only place SQL rows appear
    _render_result_table(res.dataframe)

    # Details — SQL, context, trace
    _render_details(res)
