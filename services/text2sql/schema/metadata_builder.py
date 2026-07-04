from services.text2sql.models.schema_models import TableSchema

def enrich_schema_metadata(schema: TableSchema):
    for column in schema.columns:
        column_name = column.name.lower()

        if "date" in column_name or "time" in column_name:
            column.semantic_role = "temporal"

        elif column.datatype.startswith("float"):
            column.semantic_role = "numeric_metric"

        elif column.datatype.startswith("int"):

            if column_name.startswith("is_"):
                column.semantic_role = "binary_label"

            else:
                column.semantic_role = "numeric_dimension"

        else:
            column.semantic_role = "categorical_dimension"

    return schema