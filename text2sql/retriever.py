from typing import Optional
from langchain_community.utilities import SQLDatabase
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

class LocalSchemaRetriever:
    def __init__(self, db: Optional[SQLDatabase] = None):
        """
        Initializes the schema retriever. Accepts an existing SQLDatabase instance
        or defaults to an in-memory SQLite database with StaticPool so tables persist across connections.
        """
        if db is not None:
            self.db = db
            self.engine = getattr(db, "_engine", None)
        else:
            self.engine = create_engine(
                "sqlite:///:memory:",
                connect_args={"check_same_thread": False},
                poolclass=StaticPool
            )
            self.db = SQLDatabase(self.engine)

    def get_relevant_schema(self, query: str = "", db: Optional[SQLDatabase] = None) -> dict:
        """Retrieves table names and DDL statements for context injection."""
        target_db = db if db is not None else self.db
        if not target_db:
            return {
                "retrieved_tables": [],
                "schema_info": ""
            }
        # If using default engine fallback, refresh SQLDatabase so dynamically created tables are reflected
        if (db is None or db is self.db) and self.engine is not None:
            self.db = SQLDatabase(self.engine)
            target_db = self.db

        usable_tables = target_db.get_usable_table_names()
        schema_info = target_db.get_table_info(table_names=usable_tables) if usable_tables else ""
        return {
            "retrieved_tables": usable_tables,
            "schema_info": schema_info
        }

# Global singleton instance (used as fallback)
retriever_instance = LocalSchemaRetriever()
