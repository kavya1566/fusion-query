def load_sql(uploaded_file, conn):
    """
    Load uploaded SQL script into DuckDB.

    Returns:
        list[str] : discovered table names
    """

    try:
        # read uploaded sql file
        script = uploaded_file.read().decode("utf-8")

        # execute SQL script
        conn.execute(script)

        # discover created tables
        tables = conn.execute(
            "SHOW TABLES"
        ).fetchall()

        # unpack tuples -> strings
        table_names = [table[0] for table in tables]

        return table_names

    except Exception as e:
        print(f"Error loading SQL: {str(e)}")
        return []