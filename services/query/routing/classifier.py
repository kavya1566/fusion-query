# services/query/routing/classifier.py

from services.query.models.query_models import (
    QueryRoute
)

from services.query.routing.signals import (
    _SQL_SIGNALS,
    _RAG_SIGNALS,
    _SPLIT_CONJUNCTIONS,
)


def classify_route(
    query: str
) -> QueryRoute:

    q = query.lower()

    # ---------- HYBRID ----------

    if any(
        sep in q
        for sep in _SPLIT_CONJUNCTIONS
    ):
        return QueryRoute.HYBRID

    # ---------- SQL ----------

    if any(
        signal in q
        for signal in _SQL_SIGNALS
    ):
        return QueryRoute.TEXT2SQL

    # ---------- RAG ----------

    if any(
        signal in q
        for signal in _RAG_SIGNALS
    ):
        return QueryRoute.RAG

    # ---------- fallback ----------

    return QueryRoute.RAG