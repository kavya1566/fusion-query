# services/query/routing/signals.py

_SQL_SIGNALS = {
    "how many",
    "count",
    "average",
    "avg",
    "sum",
    "total",
    "maximum",
    "minimum",
    "max",
    "min",
    "top",
    "bottom",
    "highest",
    "lowest",
    "filter",
    "group by",
    "list all",
    "show all",
    "show me",
    "rows",
    "table",
    "dataset",
}

_RAG_SIGNALS = {
    "what is",
    "what are",
    "explain",
    "describe",
    "summarise",
    "summarize",
    "objective",
    "purpose",
    "according to",
    "based on",
    "document",
    "report",
    "mention",
    "state",
    "say",
    "tell me about",
}

_SPLIT_CONJUNCTIONS = (
    " and ",
    " also ",
    " additionally ",
    " as well as ",
    "; ",
)