import time

from services.query.models.query_models import (
    QueryRequest,
    QueryResponse,
    QueryRoute,
    QueryTrace,
)

from services.embeddings.embedding_service import embed_query
from database.qdrant import search_vectors
from services.llm.ollama_service import generate_answer
from utils.observability import add_log


class RAGExecutor:

    def execute(
        self,
        request: QueryRequest,
    ) -> QueryResponse:

        trace         = []
        fallback_used = False

        try:
            t0 = time.perf_counter()

            query_embedding = embed_query(request.query)
            results         = search_vectors(query_embedding)

            # ── Case A: no chunks retrieved ───────────────────
            if not results:
                fallback_used = True
                add_log("WARN", "RAG retrieval returned 0 chunks — using empty fallback")
                rag_ms = round((time.perf_counter() - t0) * 1000)
                trace.append(QueryTrace(
                    step       = "rag_execution",
                    duration_ms= rag_ms,
                    metadata   = {
                        "chunks_retrieved": 0,
                        "sources":          [],
                        "fallback_used":    True,
                        "retry_count":      0,
                    },
                ))
                return QueryResponse(
                    success          = True,
                    route            = QueryRoute.RAG,
                    answer           = "I could not find relevant information in the uploaded documents.",
                    retrieved_context= [],
                    citations        = [],
                    trace            = trace,
                )

            chunks  = [r.payload.get("text", "")   for r in results]
            sources = [r.payload.get("source", "unknown") for r in results]
            retrieved_context = list(zip(sources, chunks))

            # ── Case B: retrieval ok, LLM may fail ───────────
            answer: str | None = None
            try:
                answer = generate_answer(request.query, retrieved_context)
            except Exception as exc:
                fallback_used = True
                add_log("WARN", f"RAG answer generation failed — returning source list. {exc}")
                answer = (
                    "Answer generation failed. "
                    "Retrieved sources: " + ", ".join(sorted(set(sources))) + "."
                )

            rag_ms = round((time.perf_counter() - t0) * 1000)

            trace.append(QueryTrace(
                step       = "rag_execution",
                duration_ms= rag_ms,
                metadata   = {
                    "chunks_retrieved": len(chunks),
                    "sources":          sources,
                    "fallback_used":    fallback_used,
                    "retry_count":      0,
                },
            ))

            return QueryResponse(
                success          = True,
                route            = QueryRoute.RAG,
                answer           = answer,
                retrieved_context= retrieved_context,
                citations        = sorted(set(sources)),
                trace            = trace,
            )

        except Exception as e:
            add_log("ERROR", f"RAG execution failed — {e}")
            return QueryResponse(
                success=False,
                route=QueryRoute.RAG,
                answer="",
                error=str(e),
                trace=trace,
            )
