import streamlit as st
from utils.observability import _init

from database.qdrant import count_vectors
from services.llm.ollama_service import OLLAMA_MODEL


# ─────────────────────────────────────────────────────────────
# HTML helpers
# ─────────────────────────────────────────────────────────────

def _health_item(name, status, label, meta):
    dot = {"ok": "ok", "warn": "warn", "error": "error"}.get(status, "ok")
    return (
        f'<div class="health-item">'
        f'<div class="health-name">{name}</div>'
        f'<div class="health-status">'
        f'<span class="health-dot {dot}"></span>{label}'
        f'</div>'
        f'<div class="health-meta">{meta}</div>'
        f'</div>'
    )


def _run_row(query, route, latency, status, ts):
    chip_cls   = "chip-success" if status == "success" else "chip-error"
    chip_label = "Success"      if status == "success" else "Error"
    route_cls  = "chip-purple"  if route  == "hybrid"  else "chip-blue"
    return (
        f'<div class="run-row">'
        f'<span class="run-query">{query}</span>'
        f'<div class="run-meta">'
        f'<span class="chip {route_cls}">{route}</span>'
        f'<span class="chip {chip_cls}">{chip_label}</span>'
        f'<span class="run-time">{latency}ms</span>'
        f'<span class="run-time">{ts}</span>'
        f'</div></div>'
    )


def _doc_state_row(filename, chunks, size, status, ts, reindex_count):
    """
    Single-row card for a document's current state.
    Shows latest status; re-index count badge appears when > 1 ingestion.
    """
    chip_cls   = "chip-success" if status == "ok" else "chip-error"
    chip_label = "Indexed"      if status == "ok" else "Error"

    reindex_badge = ""
    if reindex_count > 1:
        reindex_badge = (
            f'<span class="chip chip-warning" '
            f'style="margin-left:6px;">re-indexed ×{reindex_count}</span>'
        )

    return (
        f'<div class="ingest-row">'
        f'<span class="ingest-name">{filename}</span>'
        f'<div class="run-meta">'
        f'<span class="ingest-meta">{chunks} chunks · {size}</span>'
        f'<span class="chip {chip_cls}">{chip_label}</span>'
        f'{reindex_badge}'
        f'<span class="run-time">{ts}</span>'
        f'</div></div>'
    )


# ─────────────────────────────────────────────────────────────
# Activity feed helpers
# ─────────────────────────────────────────────────────────────

def _activity_icon(level: str) -> str:
    return {"INFO": "○", "WARN": "△", "ERROR": "✕"}.get(level.upper(), "○")


def _translate_log(entry: dict) -> str | None:
    """
    Convert an internal log message into a concise user-facing sentence.
    Returns None for entries that should be silently suppressed
    (e.g. low-value INFO lines that duplicate visible UI state).
    """
    msg   = entry["message"]
    level = entry["level"].upper()

    # ── Ingestion ────────────────────────────────────────────
    if msg.startswith("Ingestion complete"):
        # "Ingestion complete — foo.pdf (47 chunks)"
        try:
            rest     = msg.split("—", 1)[1].strip()   # "foo.pdf (47 chunks)"
            filename = rest.split("(")[0].strip()
            chunks   = rest.split("(")[1].rstrip(")").strip()
            return f"Document indexed — {filename}  ·  {chunks}"
        except Exception:
            return "Document indexed successfully."

    if "Ingestion failed" in msg or "ingestion failed" in msg.lower():
        try:
            detail = msg.split("—", 1)[1].strip() if "—" in msg else msg
            return f"Indexing failed — {detail}"
        except Exception:
            return "Document indexing failed."

    # ── Query execution ──────────────────────────────────────
    if msg.startswith("Query executed"):
        # "Query executed → text2sql | 342ms | success"
        try:
            parts   = msg.split("→", 1)[1].strip().split("|")
            route   = parts[0].strip()
            latency = parts[1].strip()
            status  = parts[2].strip()
            verb    = "completed" if status == "success" else "failed"
            return f"Query {verb} via {route}  ·  {latency}"
        except Exception:
            return "Query executed."

    if msg.startswith("Workflow completed"):
        # "Workflow completed [text2sql] — 342ms"
        try:
            route   = msg.split("[")[1].split("]")[0]
            latency = msg.split("—")[1].strip()
            return f"Query completed via {route}  ·  {latency}"
        except Exception:
            return None   # duplicate of above — suppress

    if msg.startswith("Workflow failed"):
        try:
            detail = msg.split("—", 1)[1].strip() if "—" in msg else msg
            return f"Query failed — {detail}"
        except Exception:
            return "Query failed."

    # ── SQL retries ──────────────────────────────────────────
    if "Retrying SQL generation" in msg:
        return "SQL generation retried with stricter prompt."

    if "SQL generation failed after" in msg:
        return "SQL generation failed after all attempts."

    if "SQL generation failed (attempt" in msg:
        return None   # suppress intermediate attempt noise

    # ── RAG fallbacks ────────────────────────────────────────
    if "RAG retrieval returned 0 chunks" in msg:
        return "No relevant document chunks found for this query."

    if "RAG answer generation failed" in msg:
        return "Document answer generation failed — source list returned."

    # ── LLM retries ──────────────────────────────────────────
    if "LLM call failed" in msg and "retrying" in msg.lower():
        return "LLM call failed — retrying."

    if "LLM call failed after" in msg:
        return "LLM call failed after all retry attempts."

    # ── Hybrid synthesis ─────────────────────────────────────
    if "Hybrid synthesis may have ignored" in msg:
        return "Warning: answer may not reflect the latest SQL results."

    # ── Query / workflow errors ──────────────────────────────
    if msg.startswith("Query failed"):
        detail = msg.split("—", 1)[1].strip() if "—" in msg else ""
        return f"Query failed{' — ' + detail if detail else ''}."

    # ── Suppress everything else ─────────────────────────────
    # Raw internal INFO lines that add no user value are dropped.
    return None


def _level_css(level: str) -> str:
    return {
        "INFO":  "color:var(--text-2)",
        "WARN":  "color:var(--warning)",
        "ERROR": "color:var(--error)",
    }.get(level.upper(), "color:var(--text-2)")


# ─────────────────────────────────────────────────────────────
# Main render
# ─────────────────────────────────────────────────────────────

def render_monitoring():
    _init()   # ensure all stores exist before any read

    st.markdown('<div class="mon-header">', unsafe_allow_html=True)
    st.markdown('<div class="mon-title">Monitoring</div>', unsafe_allow_html=True)
    st.markdown('<div class="mon-subtitle">FusionQuery · Live runtime observability.</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

    history        = st.session_state.execution_history   # list[dict]
    ingestions     = st.session_state.ingestion_history   # list[dict]  — full audit log
    document_state = st.session_state.document_state      # dict: filename → latest event
    logs           = st.session_state.logs                # list[dict]

    # ── A. System Health ──────────────────────────────────────
    st.markdown('<div class="section-label">System Health</div>', unsafe_allow_html=True)

    try:
        vc        = count_vectors()
        vs_label  = "Ready"
        vs_status = "ok"
        vs_meta   = f"Qdrant local · {vc} chunks"
    except Exception as exc:
        vs_label  = "Unavailable"
        vs_status = "error"
        vs_meta   = str(exc)[:60]

    doc_count = len(document_state)

    health_html = (
        '<div class="health-strip">'
        + _health_item("Vector Store", vs_status, vs_label, vs_meta)
        + _health_item("LLM",          "ok",      "Ready",  f"Ollama · {OLLAMA_MODEL}")
        + _health_item("Embeddings",   "ok",      "Loaded", "all-MiniLM-L6-v2 · 384d")
        + _health_item("Session",      "ok",      "Active", f"{len(history)} queries · {doc_count} document{'s' if doc_count != 1 else ''}")
        + '</div>'
    )
    st.markdown(health_html, unsafe_allow_html=True)

    # ── B. Query Analytics ────────────────────────────────────
    st.markdown(
        '<div class="section-label" style="margin-top:32px;">Query Analytics</div>',
        unsafe_allow_html=True,
    )

    total  = len(history)
    sql_n  = sum(1 for h in history if h["route"] == "text2sql")
    rag_n  = sum(1 for h in history if h["route"] == "rag")
    hyb_n  = sum(1 for h in history if h["route"] == "hybrid")
    avg_ms = (
        round(sum(h["latency_ms"] for h in history) / total)
        if total else 0
    )

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total Queries", total)
    c2.metric("Avg Latency",   f"{avg_ms}ms")
    c3.metric("SQL",           sql_n)
    c4.metric("RAG",           rag_n)
    c5.metric("Hybrid",        hyb_n)

    # ── C. Recent Executions ──────────────────────────────────
    st.markdown(
        '<div class="section-label" style="margin-top:32px;">Recent Executions</div>',
        unsafe_allow_html=True,
    )

    if not history:
        st.caption("No queries executed yet in this session.")
    else:
        for h in reversed(history):
            st.markdown(
                _run_row(
                    h["query"][:80],
                    h["route"],
                    h["latency_ms"],
                    h["status"],
                    h["timestamp"],
                ),
                unsafe_allow_html=True,
            )
            with st.expander("Details", expanded=False):
                if h["generated_sql"]:
                    st.code(h["generated_sql"], language="sql")
                chunks = h.get("retrieved_chunks") or []
                st.caption(f"Chunks retrieved: {len(chunks)}")
                if h.get("retry_count", 0):
                    st.caption(f"⚠ Retried {h['retry_count']} time(s)")
                if h.get("fallback_used"):
                    st.caption("⚠ Fallback answer was used")
                if h["answer_preview"]:
                    st.write(h["answer_preview"] + ("…" if len(h["answer_preview"]) == 200 else ""))

    # ── D. Retrieval Activity ─────────────────────────────────
    rag_history = [h for h in history if h["route"] in ("rag", "hybrid")]

    if rag_history:
        st.markdown(
            '<div class="section-label" style="margin-top:32px;">Retrieval Activity</div>',
            unsafe_allow_html=True,
        )
        for h in reversed(rag_history):
            with st.expander(f"{h['timestamp']}  ·  {h['query'][:60]}"):
                chunks = h.get("retrieved_chunks") or []
                if not chunks:
                    st.caption("No chunks retrieved.")
                else:
                    for source, snippet in chunks:
                        st.caption(f"📄 {source}")
                        st.write(snippet[:200] + ("…" if len(snippet) > 200 else ""))
                        st.divider()

    # ── E. Documents ──────────────────────────────────────────
    # One row per unique document (latest state).
    # Re-index history is available inside an expander per document.
    st.markdown(
        '<div class="section-label" style="margin-top:32px;">Documents</div>',
        unsafe_allow_html=True,
    )

    if not document_state:
        st.caption("No documents indexed yet in this session.")
    else:
        for filename, latest in document_state.items():
            # Count how many times this file appears in the full audit log
            all_events = [e for e in ingestions if e["filename"] == filename]
            reindex_count = len(all_events)

            st.markdown(
                _doc_state_row(
                    filename,
                    latest["chunks"],
                    latest["size"],
                    latest["status"],
                    latest["timestamp"],
                    reindex_count,
                ),
                unsafe_allow_html=True,
            )

            # Show re-index history only when the file was indexed more than once
            if reindex_count > 1:
                with st.expander(f"Indexing history  ·  {reindex_count} events", expanded=False):
                    for ev in reversed(all_events):
                        status_label = "Indexed" if ev["status"] == "ok" else "Error"
                        st.caption(
                            f"{ev['timestamp']}  ·  {status_label}  ·  "
                            f"{ev['chunks']} chunks  ·  {ev['size']}"
                        )

    # ── F. Activity ───────────────────────────────────────────
    # User-facing translation of internal logs.
    # Raw log data is never modified — only the presentation changes.
    st.markdown(
        '<div class="section-label" style="margin-top:32px;">Activity</div>',
        unsafe_allow_html=True,
    )

    # Translate and filter — most recent first
    activity_entries = []
    for entry in reversed(logs):
        human = _translate_log(entry)
        if human:
            activity_entries.append({
                "ts":    entry["timestamp"],
                "level": entry["level"],
                "text":  human,
            })

    if not activity_entries:
        st.caption("No activity yet in this session.")
    else:
        rows_html = ""
        for a in activity_entries:
            icon      = _activity_icon(a["level"])
            level_css = _level_css(a["level"])
            rows_html += (
                f'<div class="activity-row">'
                f'<span class="activity-icon" style="{level_css}">{icon}</span>'
                f'<span class="activity-text">{a["text"]}</span>'
                f'<span class="activity-ts">{a["ts"]}</span>'
                f'</div>'
            )
        st.markdown(
            f'<div class="activity-feed">{rows_html}</div>',
            unsafe_allow_html=True,
        )
