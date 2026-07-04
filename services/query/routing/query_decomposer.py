from services.query.routing.classifier import (
    classify_route
)

from services.query.models.query_models import (
    QueryRoute
)

from services.query.routing.signals import (
    _SPLIT_CONJUNCTIONS
)

def decompose_query(
    query: str
) -> tuple[str, str]:

    q = query.strip()

    for conj in _SPLIT_CONJUNCTIONS:

        if conj in q.lower():

            idx = q.lower().index(conj)

            left = q[:idx].strip()

            right = q[idx + len(conj):].strip()

            l_cls = classify_route(left)

            r_cls = classify_route(right)

            # ---------- unambiguous ----------

            if (
                l_cls == QueryRoute.TEXT2SQL
                and
                r_cls == QueryRoute.RAG
            ):
                return left, right

            if (
                l_cls == QueryRoute.RAG
                and
                r_cls == QueryRoute.TEXT2SQL
            ):
                return right, left

            # ---------- partially ambiguous ----------

            if l_cls == QueryRoute.TEXT2SQL:
                return left, right

            if r_cls == QueryRoute.TEXT2SQL:
                return right, left

            if l_cls == QueryRoute.RAG:
                return right, left

            if r_cls == QueryRoute.RAG:
                return left, right

    return q, q