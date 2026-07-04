import time

from services.query.models.query_models import (
    QueryRequest,
    QueryResponse,
    QueryRoute,
    QueryTrace,
)

from services.text2sql.generation.sql_generator import (
    generate_sql,
    generate_sql_strict,
    clean_sql,
)

from services.text2sql.execution.executor import execute_sql

from utils.observability import add_log


class Text2SQLExecutor:

    def execute(
        self,
        request: QueryRequest,
        table_registry,
    ) -> QueryResponse:

        trace         = []
        retry_count   = 0
        fallback_used = False

        try:
            t0 = time.perf_counter()

            # ── Attempt 1: normal generation ──────────────────
            sql             = None
            literal_warnings = []
            last_exc: Exception | None = None

            try:
                sql, literal_warnings = generate_sql(
                    user_query=request.query,
                    table_registry=table_registry,
                )
            except Exception as exc:
                last_exc = exc
                add_log("WARN", f"SQL generation failed (attempt 1) — retrying. {exc}")

            # ── Attempt 2: strict prompt retry ────────────────
            if sql is None:
                retry_count = 1
                add_log("WARN", "Retrying SQL generation (attempt 2) with strict prompt")
                try:
                    sql, literal_warnings = generate_sql_strict(
                        user_query=request.query,
                        table_registry=table_registry,
                    )
                except Exception as exc:
                    last_exc = exc
                    add_log("ERROR", f"SQL generation failed after 2 attempts — {exc}")
                    return QueryResponse(
                        success=False,
                        route=QueryRoute.TEXT2SQL,
                        answer="",
                        error=f"SQL generation failed after 2 attempts: {exc}",
                        trace=trace,
                    )

            # ── Execution ─────────────────────────────────────
            sql       = clean_sql(sql)
            result_df = execute_sql(sql, table_registry)
            sql_ms    = round((time.perf_counter() - t0) * 1000)

            rows, cols = result_df.shape
            answer = (
                f"Query returned {rows} row{'s' if rows != 1 else ''} "
                f"across {cols} column{'s' if cols != 1 else ''}."
            )

            trace.append(
                QueryTrace(
                    step       = "text2sql_execution",
                    duration_ms= sql_ms,
                    metadata   = {
                        "rows":          rows,
                        "warnings":      literal_warnings,
                        "retry_count":   retry_count,
                        "fallback_used": fallback_used,
                    },
                )
            )

            return QueryResponse(
                success      = True,
                route        = QueryRoute.TEXT2SQL,
                answer       = answer,
                generated_sql= sql,
                dataframe    = result_df,
                trace        = trace,
            )

        except Exception as e:
            add_log("ERROR", f"Text2SQL execution failed — {e}")
            return QueryResponse(
                success=False,
                route=QueryRoute.TEXT2SQL,
                answer="",
                error=str(e),
                trace=trace,
            )
