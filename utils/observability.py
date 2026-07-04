"""
utils/observability.py

Centralised runtime observability store.
All writes go through the three helpers below.
Reads happen directly via st.session_state in the monitoring UI.

Stores
------
st.session_state.execution_history  – last 10 query traces
st.session_state.ingestion_history  – last 10 ingestion events
st.session_state.logs               – last 100 log lines
"""

from datetime import datetime
import streamlit as st


# ── limits ────────────────────────────────────────────────────
_MAX_EXECUTIONS = 10
_MAX_INGESTIONS = 10
_MAX_LOGS       = 100


def _init():
    """Idempotent: create stores only if absent."""
    if "execution_history" not in st.session_state:
        st.session_state.execution_history = []
    if "ingestion_history" not in st.session_state:
        st.session_state.ingestion_history = []
    if "logs" not in st.session_state:
        st.session_state.logs = []
    # document_state: filename → latest ingestion event dict.
    # Kept separate from ingestion_history so the append-only audit
    # log is never mutated, while the UI can show one row per document.
    if "document_state" not in st.session_state:
        st.session_state.document_state = {}


# ── public helpers ────────────────────────────────────────────

def add_log(level: str, message: str) -> None:
    _init()
    entry = {
        "timestamp": datetime.now().strftime("%H:%M:%S"),
        "level":     level.upper(),
        "message":   message,
    }
    st.session_state.logs.append(entry)
    if len(st.session_state.logs) > _MAX_LOGS:
        st.session_state.logs = st.session_state.logs[-_MAX_LOGS:]


def record_execution(
    query:            str,
    route:            str,
    latency_ms:       float,
    status:           str,
    generated_sql:    str | None        = None,
    retrieved_chunks: list[tuple] | None = None,
    answer:           str               = "",
    retry_count:      int               = 0,
    fallback_used:    bool              = False,
) -> None:
    _init()
    trace = {
        "query":             query,
        "route":             route,
        "latency_ms":        latency_ms,
        "status":            status,
        "timestamp":         datetime.now().strftime("%H:%M:%S"),
        "generated_sql":     generated_sql or "",
        "retrieved_chunks":  retrieved_chunks or [],
        "answer_preview":    answer[:200],
        "retry_count":       retry_count,
        "fallback_used":     fallback_used,
    }
    st.session_state.execution_history.append(trace)
    if len(st.session_state.execution_history) > _MAX_EXECUTIONS:
        st.session_state.execution_history = (
            st.session_state.execution_history[-_MAX_EXECUTIONS:]
        )
    add_log("INFO", f"Query executed → {route} | {latency_ms}ms | {status}")


def record_ingestion(
    filename:    str,
    chunk_count: int,
    size_bytes:  int,
    status:      str,
) -> None:
    _init()
    size_label = (
        f"{size_bytes / (1024 * 1024):.1f} MB"
        if size_bytes >= 1024 * 1024
        else f"{size_bytes / 1024:.0f} KB"
    )
    event = {
        "filename":  filename,
        "chunks":    chunk_count,
        "size":      size_label,
        "status":    status,
        "timestamp": datetime.now().strftime("%H:%M:%S"),
    }
    st.session_state.ingestion_history.append(event)
    if len(st.session_state.ingestion_history) > _MAX_INGESTIONS:
        st.session_state.ingestion_history = (
            st.session_state.ingestion_history[-_MAX_INGESTIONS:]
        )
    # Always overwrite so document_state holds the latest event per file.
    st.session_state.document_state[filename] = event
    add_log("INFO", f"Ingestion complete — {filename} ({chunk_count} chunks)")
