from services.query.orchestration.query_graph import (
    query_graph
)

from services.query.models.query_models import (
    QueryResponse
)


class QueryEngine:

    def __init__(
        self,
        table_registry=None,
    ):

        self.table_registry = (
            table_registry
        )

    def run(
        self,
        query: str,
    ) -> QueryResponse:

        state = query_graph.invoke(

            {
                "query": query,

                "table_registry":
                    self.table_registry,

                "route": None,

                "response": None,
            }

        )

        return state["response"]