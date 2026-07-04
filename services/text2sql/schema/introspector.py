from services.text2sql.models.schema_models import (ColumnSchema, TableSchema)

def infer_schema(df, table_name):
    columns = []

    for column_name, d_type in df.dtypes.items():
        column_schema = ColumnSchema(
            name=column_name,
            datatype=str(d_type)
        )
        columns.append(column_schema)

    schema = TableSchema(
        table_name=table_name,
        columns=columns,
        row_count=len(df),
        source_type="csv"
    )

    return schema

from services.text2sql.models.schema_models import (
    ColumnSchema,
    TableSchema
)

def infer_schema_from_duckdb(conn, table_name):
    """
    Infer schema directly from a DuckDB table.
    """

    columns = []

    describe_result = conn.execute(
        f"DESCRIBE {table_name}"
    ).fetchall()

   # ---------- PRIMARY KEY LOOKUP ----------

    pk_result = conn.execute(
        f"""
        SELECT column_name
        FROM information_schema.key_column_usage
        WHERE table_name = '{table_name}'
        """
    ).fetchall()

    primary_keys = {
        row[0]
        for row in pk_result
    }

    # ---------- FOREIGN KEY LOOKUP ----------

    # ---------- FOREIGN KEY LOOKUP ----------

    fk_result = conn.execute(
    f"""
    SELECT
        kcu.column_name,
        ccu.table_name,
        ccu.column_name
    FROM information_schema.table_constraints tc

    JOIN information_schema.key_column_usage kcu
        ON tc.constraint_name = kcu.constraint_name

    JOIN information_schema.constraint_column_usage ccu
        ON tc.constraint_name = ccu.constraint_name

    WHERE
        tc.constraint_type = 'FOREIGN KEY'
        AND tc.table_name = '{table_name}'
    """
    ).fetchall()

    print("FK RESULT:", fk_result)

    foreign_keys = {}
    for row in fk_result:

        local_column = row[0]

        referenced_table = row[1]

        referenced_column = row[2]

        foreign_keys[local_column] = (
            f"{referenced_table}.{referenced_column}"
        )

    # ---------- COLUMN BUILD ----------

    for row in describe_result:

        column_name = row[0]
        datatype = row[1]

        column_schema = ColumnSchema(
            name=column_name,
            datatype=str(datatype),

            is_primary_key=(
                column_name in primary_keys
            ),

            foreign_key_reference=(
                foreign_keys.get(column_name)
            )
        )

        columns.append(column_schema)

    # ---------- ROW COUNT ----------

    row_count = conn.execute(
        f"SELECT COUNT(*) FROM {table_name}"
    ).fetchone()[0]

    schema = TableSchema(
        table_name=table_name,
        columns=columns,

        row_count=row_count,

        source_type="sql",
    )

    return schema