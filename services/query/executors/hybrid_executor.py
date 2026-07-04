import time
import re

from services.query.executors.text2sql_executor import Text2SQLExecutor
from services.query.executors.rag_executor import RAGExecutor

from services.query.models.query_models import (
    QueryRequest,
    QueryResponse,
    QueryRoute,
    QueryTrace,
)

from services.llm.synthesis_service import synthesize
from services.query.routing.query_decomposer import decompose_query
from utils.observability import add_log


# Keywords that signal the answer must be grounded in SQL ranking/aggregation.
_NUMERIC_INTENT = re.compile(
    r"\b(most|least|top|count|total|sum|average|highest|lowest|rank|how many|percent)\b",
    re.IGNORECASE,
)


class HybridExecutor:

    def __init__(self):
        self.sql_executor = Text2SQLExecutor()
        self.rag_executor = RAGExecutor()

    def execute(
        self,
        request: QueryRequest,
        table_registry,
    ) -> QueryResponse:

        t_start = time.perf_counter()
        trace   = []

        sql_query, rag_query = decompose_query(request.query)

        # ── SQL leg ───────────────────────────────────────────
        sql_response = self.sql_executor.execute(
            QueryRequest(query=sql_query),
            table_registry,
        )
        sql_success = sql_response.success
        trace.extend(sql_response.trace)

        # Serialize actual row data the synthesizer must read.
        # Markdown table format is parsed most reliably by small LLMs.
        # Cap at 10 rows to keep the prompt bounded.
        if sql_success and sql_response.dataframe is not None and not sql_response.dataframe.empty:
            try:
                df_summary = sql_response.dataframe.head(10).to_markdown(index=False)
            except Exception:
                # tabulate not installed — fall back to to_string
                df_summary = sql_response.dataframe.head(10).to_string(index=False)
        else:
            df_summary = "No SQL results available."

        # ── RAG leg ───────────────────────────────────────────
        rag_response = self.rag_executor.execute(
            QueryRequest(query=rag_query)
        )
        rag_success = rag_response.success
        trace.extend(rag_response.trace)

        retrieved_context: list[tuple[str, str]] = (
            rag_response.retrieved_context or []
        )

        # ── Synthesis ─────────────────────────────────────────
        answer = synthesize(
            question          = request.query,
            sql_success       = sql_success,
            sql_answer        = sql_response.answer,
            sql               = sql_response.generated_sql or "",
            df_summary        = df_summary,
            rag_success       = rag_success,
            rag_answer        = rag_response.answer,
            retrieved_context = retrieved_context,
        )

        # ── Post-synthesis verification ───────────────────────
        # If the query had numeric/ranking intent and SQL succeeded,
        # check whether the top SQL value appears in the answer.
        # A miss indicates the synthesizer ignored the data.
        if sql_success and _NUMERIC_INTENT.search(request.query):
            if sql_response.dataframe is not None and not sql_response.dataframe.empty:
                first_val = str(sql_response.dataframe.iloc[0, 0])
                if first_val and first_val.lower() not in answer.lower():
                    add_log(
                        "WARN",
                        f"Hybrid synthesis may have ignored SQL results. "
                        f"Expected SQL top value '{first_val}' not found in answer.",
                    )

        total_ms = round((time.perf_counter() - t_start) * 1000)

        sources = sorted({src for src, _ in retrieved_context})

        trace.append(
            QueryTrace(
                step        = "hybrid_synthesis",
                duration_ms = total_ms,
                metadata    = {
                    "query":            request.query,
                    "sql_query":        sql_query,
                    "rag_query":        rag_query,
                    "sql_success":      sql_success,
                    "rag_success":      rag_success,
                    "sql_rows":         len(sql_response.dataframe)
                                        if sql_success and sql_response.dataframe is not None
                                        else 0,
                    "retrieved_chunks": len(retrieved_context),
                    "sources":          sources,
                    "status":           "success" if (sql_success or rag_success) else "error",
                    "sql_error":        sql_response.error or "",
                    "rag_error":        rag_response.error or "",
                },
            )
        )

        overall_success = sql_success or rag_success

        return QueryResponse(
            success           = overall_success,
            route             = QueryRoute.HYBRID,
            answer            = answer,
            generated_sql     = sql_response.generated_sql,
            dataframe         = sql_response.dataframe,
            retrieved_context = retrieved_context,
            citations         = sources,
            trace             = trace,
            error             = None if overall_success else "Both SQL and RAG legs failed.",
        )
