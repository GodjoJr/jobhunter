from alembic import context
from sqlalchemy import create_engine

from jobhunter.core.config import settings

engine = create_engine(settings.database_url)
with engine.connect() as connection:
    connection.exec_driver_sql("CREATE SCHEMA IF NOT EXISTS alembic")
    connection.commit()
    context.configure(connection=connection, target_metadata=None, version_table_schema="alembic")
    with context.begin_transaction():
        context.run_migrations()
