import hashlib
import os
import threading
from typing import Any, Optional, Dict, Tuple, List
from ingestion.dynamic_sql_ingest import create_dynamic_duckdb
from ingestion.dynamic_rag_ingest import create_dynamic_vectorstore

class SessionStoreRegistry:
    """
    Thread-safe registry for session-scoped DuckDB connections and Qdrant vector stores.
    Caches stores keyed by session_id and a hash of input files to eliminate redundant ingestion.
    """
    def __init__(self):
        self._lock = threading.RLock()
        # Storage dictionary keyed by (session_id, files_hash)
        self._cache: Dict[Tuple[str, str], Dict[str, Any]] = {}
        # Track the active files_hash per session_id
        self._session_hashes: Dict[str, str] = {}

    def compute_files_hash(self, files: List[str]) -> str:
        """
        Computes a deterministic hash of the provided file paths, modification times, sizes, and contents.
        """
        if not files:
            return "empty"
        hasher = hashlib.sha256()
        for f in sorted(files):
            abs_path = os.path.abspath(f)
            hasher.update(abs_path.encode("utf-8"))
            if os.path.exists(f):
                try:
                    stat = os.stat(f)
                    hasher.update(str(stat.st_mtime_ns).encode("utf-8"))
                    hasher.update(str(stat.st_size).encode("utf-8"))
                    with open(f, "rb") as fh:
                        while chunk := fh.read(65536):
                            hasher.update(chunk)
                except Exception as exc:
                    hasher.update(f"err:{exc}".encode("utf-8"))
            else:
                hasher.update(b"missing")
        return hasher.hexdigest()

    def compute_session_hash(self, sql_files: List[str], rag_files: List[str]) -> str:
        """Computes a combined hash for both SQL and RAG input file sets."""
        sql_hash = self.compute_files_hash(sql_files)
        rag_hash = self.compute_files_hash(rag_files)
        return f"sql:{sql_hash}|rag:{rag_hash}"

    def get(self, session_id: str, files_hash: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Retrieves cached entry for session_id.
        If files_hash is provided, returns entry only if hashes match.
        """
        with self._lock:
            if files_hash is not None:
                return self._cache.get((session_id, files_hash))
            active_hash = self._session_hashes.get(session_id)
            if active_hash:
                return self._cache.get((session_id, active_hash))
            return None

    def set(
        self,
        session_id: str,
        files_hash: str,
        duckdb_conn: Any = None,
        qdrant_store: Any = None
    ) -> Dict[str, Any]:
        """
        Caches or updates the stores for a session and its files hash.
        Invalidates any stale entries for this session if the files hash has changed.
        """
        with self._lock:
            old_hash = self._session_hashes.get(session_id)
            if old_hash and old_hash != files_hash:
                self._cache.pop((session_id, old_hash), None)

            key = (session_id, files_hash)
            entry = self._cache.get(key, {})
            if duckdb_conn is not None:
                entry["duckdb_conn"] = duckdb_conn
            if qdrant_store is not None:
                entry["qdrant_store"] = qdrant_store
            entry["session_id"] = session_id
            entry["files_hash"] = files_hash

            self._cache[key] = entry
            self._session_hashes[session_id] = files_hash
            return entry

    def invalidate(self, session_id: str) -> bool:
        """Invalidates all cached entries for a session."""
        with self._lock:
            had_entry = False
            keys_to_remove = [k for k in self._cache if k[0] == session_id]
            for k in keys_to_remove:
                del self._cache[k]
                had_entry = True
            if session_id in self._session_hashes:
                del self._session_hashes[session_id]
                had_entry = True
            return had_entry

    def clear(self) -> None:
        """Clears all cached entries across all sessions."""
        with self._lock:
            self._cache.clear()
            self._session_hashes.clear()

    def get_or_create_stores(
        self,
        session_id: str,
        sql_files: List[str],
        rag_files: List[str],
        intent: Optional[str] = None
    ) -> Tuple[Any, Any]:
        """
        Lazily retrieves or creates DuckDB and Qdrant stores for a session based on file hashes and intent.
        """
        with self._lock:
            files_hash = self.compute_session_hash(sql_files, rag_files)
            entry = self.get(session_id, files_hash)

            # If files have changed or session not in cache, clear stale session data
            if entry is None:
                self.invalidate(session_id)
                entry = {}

            duckdb_conn = entry.get("duckdb_conn")
            qdrant_store = entry.get("qdrant_store")

            # Ingest DuckDB if needed (for SQL or HYBRID queries, or when intent is unspecified)
            need_sql = (intent is None or intent.upper() in ("SQL", "HYBRID")) and bool(sql_files)
            if duckdb_conn is None and need_sql:
                print(f"[Dynamic Ingest] Creating DuckDB in-memory database for session '{session_id}'...")
                duckdb_conn = create_dynamic_duckdb(sql_files)
                self.set(session_id, files_hash, duckdb_conn=duckdb_conn)
            elif duckdb_conn is not None:
                print(f"[Dynamic Ingest] Reusing cached DuckDB connection for session '{session_id}'.")

            # Ingest Qdrant if needed (for RAG or HYBRID queries, or when intent is unspecified)
            need_rag = (intent is None or intent.upper() in ("RAG", "HYBRID")) and bool(rag_files)
            if qdrant_store is None and need_rag:
                print(f"[Dynamic Ingest] Creating Qdrant vector store for session '{session_id}'...")
                qdrant_store = create_dynamic_vectorstore(rag_files, session_id=session_id)
                self.set(session_id, files_hash, qdrant_store=qdrant_store)
            elif qdrant_store is not None:
                print(f"[Dynamic Ingest] Reusing cached Qdrant vector store for session '{session_id}'.")

            return duckdb_conn, qdrant_store

    def __getitem__(self, key):
        with self._lock:
            if isinstance(key, tuple):
                return self._cache[key]
            active_hash = self._session_hashes[key]
            return self._cache[(key, active_hash)]

    def __setitem__(self, key, value):
        with self._lock:
            if isinstance(key, tuple):
                self._cache[key] = value
                self._session_hashes[key[0]] = key[1]
            elif isinstance(key, str):
                files_hash = value.get("files_hash", "default")
                self._cache[(key, files_hash)] = value
                self._session_hashes[key] = files_hash

    def __contains__(self, key):
        with self._lock:
            if isinstance(key, tuple):
                return key in self._cache
            return key in self._session_hashes

    def __len__(self):
        with self._lock:
            return len(self._cache)

# Global singleton registry instance
session_store_registry = SessionStoreRegistry()
