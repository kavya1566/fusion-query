from services.text2sql.onboarding.registry import TableRegistry

_CATEGORICAL_ROLES = {"categorical_dimension", "binary_label"}
_MAX_SAMPLES = 10


def build_schema_context(table_registry: TableRegistry) -> str:
    context = ""

    for table in table_registry.list_tables():
        context += f"TABLE: {table.table_name}\n"
        context += f"ROWS:  {table.row_count}\n"
        context += "COLUMNS:\n"

        entry = table_registry.tables.get(table.table_name)
        df    = entry["dataframe"] if entry else None

        for column in table.columns:
            metadata = [
                f"type={column.datatype}",
                f"role={column.semantic_role}",
            ]

            if column.is_primary_key:
                metadata.append("PRIMARY KEY")

            context += (
                f"  {column.name}"
                f"  [{' , '.join(metadata)}]\n"
            )
            if column.foreign_key_reference:

                context += (
                    f"    FOREIGN KEY -> "
                    f"{column.foreign_key_reference}\n"
                )
            # For categorical columns emit an explicit allowed-values block
            # so the LLM treats them as a closed enumeration, not suggestions.
            if (
                df is not None
                and column.name in df.columns
                and column.semantic_role in _CATEGORICAL_ROLES
            ):
                samples = (
                    df[column.name]
                    .dropna()
                    .astype(str)
                    .unique()[:_MAX_SAMPLES]
                    .tolist()
                )
                if samples:
                    context += "    ALLOWED VALUES (use exactly as shown):\n"
                    for s in samples:
                        context += f"      - {s}\n"

        context += "\n"

    return context