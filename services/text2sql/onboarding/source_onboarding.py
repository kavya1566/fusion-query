from services.text2sql.onboarding.csv_loader import load_csv
from services.text2sql.onboarding.sql_loader import load_sql
import streamlit as st

from services.text2sql.schema.introspector import (
    infer_schema,
    infer_schema_from_duckdb
)

from services.text2sql.schema.metadata_builder import (
    enrich_schema_metadata
)

import duckdb


def onboard_source(uploaded_file, registry):

    filename = uploaded_file.name.lower()

    # ---------- CSV PATH ----------

    if filename.endswith(".csv"):

        df = load_csv(uploaded_file)

        if df is None:
            return

        table_name = filename.replace(".csv", "")

        schema = infer_schema(
            df,
            table_name
        )

        schema = enrich_schema_metadata(schema)

        registry.register_table(
            schema,
            df
        )

    # ---------- SQL PATH ----------

    elif filename.endswith(".sql"):

        conn = duckdb.connect(":memory:")

        table_names = load_sql(
            uploaded_file,
            conn
        )

        for table_name in table_names:

            schema = infer_schema_from_duckdb(
                conn,
                table_name
            )
            st.write(schema)

            schema = enrich_schema_metadata(
                schema
            )

            df = conn.execute(
                f"SELECT * FROM {table_name}"
            ).fetchdf()

            registry.register_table(
                schema,
                df
            )