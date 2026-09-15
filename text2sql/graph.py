from langgraph.graph import StateGraph, START, END
from text2sql.state import SQLState
from text2sql.nodes import (
    intent_classifier_node,
    table_retriever_node,
    query_planner_node,
    sql_generator_node,
    sql_validator_node,
    query_executor_node,
    response_validator_node,
    response_generator_node,
    exit_node
)
from text2sql.router import route_intent, route_sql_validation, route_response_validation

def build_text2sql_graph():
    workflow = StateGraph(SQLState)

    # Register Nodes
    workflow.add_node("intent_classifier", intent_classifier_node)
    workflow.add_node("table_retriever", table_retriever_node)
    workflow.add_node("query_planner", query_planner_node)
    workflow.add_node("sql_generator", sql_generator_node)
    workflow.add_node("sql_validator", sql_validator_node)
    workflow.add_node("query_executor", query_executor_node)
    workflow.add_node("response_validator", response_validator_node)
    workflow.add_node("response_generator", response_generator_node)
    workflow.add_node("exit", exit_node)

    # Base Edges
    workflow.add_edge(START, "intent_classifier")
    workflow.add_edge("response_generator", "exit")
    workflow.add_edge("exit", END)

    # SQL Generation Sequence
    workflow.add_edge("table_retriever", "query_planner")
    workflow.add_edge("query_planner", "sql_generator")
    workflow.add_edge("sql_generator", "sql_validator")

    # Intent Router
    workflow.add_conditional_edges(
        "intent_classifier",
        route_intent,
        {
            "query_planner": "table_retriever",
            "exit": "exit"
        }
    )

    # SQL Validation Dynamic Feedback Loop
    workflow.add_conditional_edges(
        "sql_validator",
        route_sql_validation,
        {
            "query_executor": "query_executor",
            "query_planner": "query_planner",
            "exit": "exit"
        }
    )

    # SQL Execution Edge
    workflow.add_edge("query_executor", "response_validator")

    # Response Validation Edge
    workflow.add_conditional_edges(
        "response_validator",
        route_response_validation,
        {
            "response_generator": "response_generator",
            "query_planner": "query_planner",
            "exit": "exit"
        }
    )

    return workflow.compile()
