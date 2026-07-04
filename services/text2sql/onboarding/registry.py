import re
from services.text2sql.models.schema_models import TableSchema


def normalize_table_name(raw: str) -> str:
    """
    Convert any string into a safe SQL identifier.
    Single source of truth — used by onboarding, prompt_builder, and executor.

    Rules:
    - lowercase
    - replace spaces, hyphens, dots with underscores
    - strip leading digits (prefix with t_)
    - collapse consecutive underscores
    - strip leading/trailing underscores
    """
    name = raw.lower()
    name = re.sub(r"[\s\-\.]+", "_", name)   # spaces/hyphens/dots → _
    name = re.sub(r"[^a-z0-9_]", "", name)    # remove anything else
    name = re.sub(r"_+", "_", name)            # collapse consecutive _
    name = name.strip("_")
    if name and name[0].isdigit():
        name = "t_" + name
    return name or "table"


class TableRegistry:
    def __init__(self):
        self.tables = {}

    def register_table(self, schema: TableSchema, dataframe):
        # Always store under the normalized name — canonical key
        canonical = normalize_table_name(schema.table_name)
        schema.table_name = canonical
        self.tables[canonical] = {
            "schema": schema,
            "dataframe": dataframe,
        }

    def get_table(self, table_name: str):
        return self.tables.get(normalize_table_name(table_name))

    def list_tables(self):
        return [table["schema"] for table in self.tables.values()]