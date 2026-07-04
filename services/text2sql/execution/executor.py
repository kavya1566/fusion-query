import duckdb


def execute_sql(sql_query, table_registry):
    # Explicit :memory: guarantees a fully isolated connection every call.
    # duckdb.connect() without args can return the shared default DB in some
    # DuckDB versions, causing register() to create name[1] aliases on repeat calls.
    connection = duckdb.connect(":memory:")

    for table_name, table_data in table_registry.tables.items():
        connection.register(table_name, table_data["dataframe"])

    return connection.execute(sql_query).fetchdf()