import streamlit as st
from services.ingestion.pdf_loader import save_uploaded_file, extract_text_from_pdf
from services.ingestion.chunker import chunk_text
from services.embeddings.embedding_service import generate_embeddings
from database.qdrant import initialize_collection, list_collections, store_embeddings, count_vectors
from services.text2sql.onboarding.registry import TableRegistry
from services.text2sql.onboarding.source_onboarding import onboard_source
from utils.observability import record_ingestion, add_log


def _chip(label, variant="success"):
    return f'<span class="chip chip-{variant}">{label}</span>'


def _doc_row(name, size, status="ok"):
    variant = "success" if status == "ok" else "warning"
    label   = "Indexed" if status == "ok" else "Processing"
    return f"""
    <div class="doc-row">
        <span class="doc-row-name">{name}</span>
        <div style="display:flex;align-items:center;gap:10px;">
            <span class="row-meta">{size}</span>
            {_chip(label, variant)}
        </div>
    </div>"""


def _render_schema_panel(table, registry):
    """Render a schema + preview panel for a registered table."""
    entry = registry.tables.get(table.table_name)
    df    = entry["dataframe"] if entry else None

    header = f"""
    <div class="schema-panel">
        <div class="schema-panel-header">
            <span class="schema-panel-name">{table.table_name}</span>
            <span class="schema-panel-meta">{table.row_count} rows · {table.source_type.upper()}</span>
        </div>
    </div>"""
    st.markdown(header, unsafe_allow_html=True)

    with st.expander(f"▸  {table.table_name}", expanded=False):
        # ── Columns sub-section ──────────────────────────────
        st.markdown(
            '<div class="section-label" style="margin-top:4px;">Columns</div>',
            unsafe_allow_html=True,
        )

        col_rows = ""
        for col in table.columns:
            role_badge = (
                f'<span class="col-role">{col.semantic_role}</span>'
                if col.semantic_role else ""
            )
            pk_badge = (
                '<span class="col-role" style="color:var(--accent-soft);'
                'border-color:var(--accent-ring);">PK</span>'
                if col.is_primary_key else ""
            )
            col_rows += f"""
            <tr>
                <td><span class="col-name">{col.name}</span></td>
                <td><span class="col-type">{col.datatype}</span></td>
                <td>{role_badge} {pk_badge}</td>
            </tr>"""

        st.markdown(
            f"""
            <table class="schema-col-table">
                <thead>
                    <tr>
                        <th>Column</th>
                        <th>Type</th>
                        <th>Role</th>
                    </tr>
                </thead>
                <tbody>{col_rows}</tbody>
            </table>
            """,
            unsafe_allow_html=True,
        )

        # ── Preview sub-section ──────────────────────────────
        if df is not None and not df.empty:
            st.markdown(
                '<div class="section-label" style="margin-top:16px;">Preview  '
                '<span style="font-size:10px;text-transform:none;letter-spacing:0;">'
                '(first 5 rows)</span></div>',
                unsafe_allow_html=True,
            )
            st.dataframe(
                df.head(5),
                use_container_width=True,
                hide_index=True,
            )


def render_data_sources():

    st.markdown('<div class="page-header">', unsafe_allow_html=True)
    st.markdown('<div class="page-title">Data Sources</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="page-subtitle">Connect structured databases and upload documents for FusionQuery to search across.</div>',
        unsafe_allow_html=True,
    )
    st.markdown('</div>', unsafe_allow_html=True)

    # ── Session state ─────────────────────────────────────────
    if "table_registry" not in st.session_state:
        st.session_state.table_registry = TableRegistry()
    table_registry = st.session_state.table_registry

    col1, col2 = st.columns(2, gap="large")

    # ── SQL Card ──────────────────────────────────────────────
    with col1:
        st.markdown(
            """
            <div class="card">
                <div class="card-title">SQL Sources</div>
                <div class="card-subtitle">Upload CSV or SQL files. FusionQuery will register them as queryable tables.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        up_col, btn_col = st.columns([3, 2])

        with up_col:
            uploaded_source = st.file_uploader(
                "Upload Source",
                type=["csv", "sql"],
                key="source_upload",
                label_visibility="collapsed",
            )

            if uploaded_source is not None:
                onboard_source(uploaded_source, table_registry)
                st.success(f"Loaded: {uploaded_source.name}")

        with btn_col:
            if st.button("＋ Connect Database", use_container_width=True):
                st.info("Database connection modal — coming soon.")

        # ── Registered tables ──────────────────────────────────
        registered_tables = table_registry.list_tables()
        st.markdown(
            f'<div class="section-label">Loaded Tables <span>({len(registered_tables)})</span></div>',
            unsafe_allow_html=True,
        )

        if registered_tables:
            for table in registered_tables:
                _render_schema_panel(table, table_registry)
        else:
            st.markdown(
                '<div class="query-hint">No tables loaded yet. Upload a CSV or SQL file to get started.</div>',
                unsafe_allow_html=True,
            )

    # ── Document Card ─────────────────────────────────────────
    with col2:
        st.markdown(
            """
            <div class="card">
                <div class="card-title">Document Sources</div>
                <div class="card-subtitle">Upload PDFs, text files, or Word documents. FusionQuery will chunk, embed, and index them for semantic retrieval.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        uploaded_docs = st.file_uploader(
            "Upload Documents",
            type=["pdf", "txt", "docx"],
            accept_multiple_files=True,
            key="doc_upload",
            label_visibility="collapsed",
        )

        if "indexed_docs" not in st.session_state:
            st.session_state.indexed_docs = set()

        if uploaded_docs:
            initialize_collection()
            for doc in uploaded_docs:
                if doc.name in st.session_state.indexed_docs:
                    continue
                try:
                    saved_path = save_uploaded_file(doc)
                    pages      = extract_text_from_pdf(saved_path)
                    chunks     = chunk_text(pages)
                    texts      = [c["text"] for c in chunks]
                    embeddings = generate_embeddings(texts)
                    store_embeddings(chunks, embeddings, doc.name)
                    record_ingestion(
                        filename    = doc.name,
                        chunk_count = len(chunks),
                        size_bytes  = doc.size,
                        status      = "ok",
                    )
                    st.session_state.indexed_docs.add(doc.name)
                    st.success(f"Indexed: {doc.name}  ·  {len(chunks)} chunks")
                except Exception as e:
                    record_ingestion(
                        filename    = doc.name,
                        chunk_count = 0,
                        size_bytes  = doc.size,
                        status      = "error",
                    )
                    add_log("ERROR", f"Ingestion failed — {doc.name}: {e}")
                    st.error(f"Failed to index {doc.name}: {e}")

        # ── Vector store stats ─────────────────────────────────
        try:
            vector_count     = count_vectors()
            collections      = list_collections()
            collection_names = [c.name for c in collections.collections]
        except Exception:
            vector_count     = 0
            collection_names = []

        st.markdown(
            '<div class="section-label">Knowledge Base</div>',
            unsafe_allow_html=True,
        )

        if vector_count == 0:
            st.markdown(
                '<div class="query-hint">No documents indexed yet. Upload a PDF to build the knowledge base.</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f"""
                <div class="stat-strip">
                    <div class="stat-item">
                        <div class="stat-value accent">{vector_count}</div>
                        <div class="stat-label">Total Chunks</div>
                    </div>
                    <div class="stat-item">
                        <div class="stat-value">{len(collection_names)}</div>
                        <div class="stat-label">Collections</div>
                    </div>
                    <div class="stat-item">
                        <div class="stat-value"><span class="status-dot"></span>Ready</div>
                        <div class="stat-label">Embedding Status</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.markdown(
            '<div style="margin-top:12px;"></div>',
            unsafe_allow_html=True,
        )
        st.caption("PDF, TXT, DOCX supported · Embedded with all-MiniLM-L6-v2 · 384 dimensions")
