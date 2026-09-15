from langchain_community.utilities import SQLDatabase
from sqlalchemy import create_engine, MetaData, Table, Column, Integer, String, Float, ForeignKey

class LocalSchemaRetriever:
    def __init__(self):
        # Create an in-memory SQLite database
        self.engine = create_engine("sqlite:///:memory:")
        self._init_mock_db()
        self.db = SQLDatabase(self.engine)

    def _init_mock_db(self):
        metadata = MetaData()

        # Users Table
        users_table = Table('users', metadata,
            Column('user_id', Integer, primary_key=True),
            Column('name', String),
            Column('email', String),
            Column('created_at', String)
        )

        # Products Table
        products_table = Table('products', metadata,
            Column('product_id', Integer, primary_key=True),
            Column('product_name', String),
            Column('price', Float),
            Column('category', String)
        )

        # Orders Table
        orders_table = Table('orders', metadata,
            Column('order_id', Integer, primary_key=True),
            Column('user_id', Integer, ForeignKey('users.user_id')),
            Column('product_id', Integer, ForeignKey('products.product_id')),
            Column('amount', Float),
            Column('order_date', String)
        )

        metadata.create_all(self.engine)

        # Populate mock dataset
        with self.engine.begin() as conn:
            conn.execute(users_table.insert(), [
                {'user_id': 1, 'name': 'Alice Smith', 'email': 'alice@example.com', 'created_at': '2024-01-01'},
                {'user_id': 2, 'name': 'Bob Jones', 'email': 'bob@example.com', 'created_at': '2024-01-02'},
                {'user_id': 3, 'name': 'Charlie Brown', 'email': 'charlie@example.com', 'created_at': '2024-01-03'},
                {'user_id': 4, 'name': 'Diana Prince', 'email': 'diana@example.com', 'created_at': '2024-01-04'},
                {'user_id': 5, 'name': 'Evan Wright', 'email': 'evan@example.com', 'created_at': '2024-01-05'},
                {'user_id': 6, 'name': 'Fiona Gallagher', 'email': 'fiona@example.com', 'created_at': '2024-01-06'},
            ])
            conn.execute(products_table.insert(), [
                {'product_id': 101, 'product_name': 'Laptop Pro', 'price': 1200.0, 'category': 'Electronics'},
                {'product_id': 102, 'product_name': 'Smartphone X', 'price': 800.0, 'category': 'Electronics'},
                {'product_id': 103, 'product_name': 'Wireless Headphones', 'price': 150.0, 'category': 'Accessories'},
            ])
            conn.execute(orders_table.insert(), [
                {'order_id': 1, 'user_id': 1, 'product_id': 101, 'amount': 2400.0, 'order_date': '2024-02-01'},
                {'order_id': 2, 'user_id': 2, 'product_id': 102, 'amount': 1600.0, 'order_date': '2024-02-02'},
                {'order_id': 3, 'user_id': 3, 'product_id': 103, 'amount': 300.0, 'order_date': '2024-02-03'},
                {'order_id': 4, 'user_id': 4, 'product_id': 101, 'amount': 1200.0, 'order_date': '2024-02-04'},
                {'order_id': 5, 'user_id': 5, 'product_id': 102, 'amount': 800.0, 'order_date': '2024-02-05'},
                {'order_id': 6, 'user_id': 1, 'product_id': 103, 'amount': 450.0, 'order_date': '2024-02-06'},
                {'order_id': 7, 'user_id': 2, 'product_id': 101, 'amount': 1200.0, 'order_date': '2024-02-07'},
            ])

    def get_relevant_schema(self, query: str) -> dict:
        """Retrieves table names and DDL statements for context injection."""
        usable_tables = self.db.get_usable_table_names()
        schema_info = self.db.get_table_info(table_names=usable_tables)
        return {
            "retrieved_tables": usable_tables,
            "schema_info": schema_info
        }

# Global singleton instance
retriever_instance = LocalSchemaRetriever()
