from typing import TypedDict, Optional

from services.query.models.query_models import (
    QueryResponse,
    QueryRoute,
)


class QueryGraphState(TypedDict):

    query:          str
    table_registry: object
    route:          Optional[QueryRoute]
    response:       Optional[QueryResponse]
    workflow_start: float        # perf_counter() set by router_node
    graph_metadata: dict         # populated by monitoring_node