from qdrant_client import QdrantClient
from qdrant_client.models import (
    VectorParams,
    Distance,
    PointStruct
)
from config.settings import (
    QDRANT_COLLECTION,
    QDRANT_VECTOR_SIZE,
    QDRANT_HOST,
    QDRANT_PORT,
    RAG_RETRIEVAL_LIMIT,
    RAG_RETURN_LIMIT,
)

import streamlit as st
import hashlib

@st.cache_resource
def get_client():
    try:
        return QdrantClient(
            host=QDRANT_HOST,
            port=QDRANT_PORT,
        )
    except Exception as exc:
        raise RuntimeError(
             "Failed to connect to the Qdrant server. "
             "Ensure the Qdrant container is running and reachable."
        ) from exc


def initialize_collection():
    client = get_client()
    existing = [
        c.name for c in client.get_collections().collections
    ]
    if QDRANT_COLLECTION not in existing:
        client.create_collection(
            collection_name=QDRANT_COLLECTION,
            vectors_config=VectorParams(
                size=QDRANT_VECTOR_SIZE,
                distance=Distance.COSINE,
            ),
        )


def list_collections():
    return get_client().get_collections()


def count_vectors() -> int:
    client = get_client()
    existing = [c.name for c in client.get_collections().collections]
    if QDRANT_COLLECTION not in existing:
        return 0
    return client.count(collection_name=QDRANT_COLLECTION).count

def _point_id(document_name: str, chunk_idx: int) -> int:
    key = f"{document_name}:{chunk_idx}"
    digest = hashlib.sha256(key.encode()).hexdigest()
    return int(digest[:16], 16)


def store_embeddings(
    chunks: list[dict],
    embeddings,
    document_name: str,
):
    """
    chunks : list of dicts from chunk_text(), each containing
             'text', 'page', and 'chunk_id'.
    embeddings : numpy array from generate_embeddings().
    """
    initialize_collection()

    client = get_client()

    points = [
        PointStruct(
            id=_point_id(document_name, chunk["chunk_id"]),
            vector=embedding.tolist(),
            payload={
                "text":     chunk["text"],
                "source":   document_name,
                "chunk_id": chunk["chunk_id"],
                "page":     chunk["page"],
            },
        )
        for chunk, embedding in zip(chunks, embeddings)
    ]

    batch_size = 100
    for i in range(0, len(points), batch_size):
        client.upsert(
            collection_name=QDRANT_COLLECTION,
            points=points[i : i + batch_size],
        )


def _normalise(text: str) -> str:
    """Collapse whitespace for duplicate detection."""
    return " ".join(text.lower().split())


def search_vectors(query_embedding) -> list:
    """
    Fetch _RETRIEVAL_LIMIT candidates, deduplicate by normalised text,
    and return the top _RETURN_LIMIT unique points ordered by score.
    """
    candidates = get_client().query_points(
        collection_name=QDRANT_COLLECTION,
        query=query_embedding.tolist(),
        limit=RAG_RETRIEVAL_LIMIT,
    ).points

    seen:   set[str] = set()
    unique: list     = []

    for point in candidates:          # already ordered by score descending
        norm = _normalise(point.payload.get("text", ""))
        if norm not in seen:
            seen.add(norm)
            unique.append(point)
        if len(unique) == RAG_RETURN_LIMIT:
            break

    return unique