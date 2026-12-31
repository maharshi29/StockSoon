from alembic import context

from stocksoon.database.schema import engine, meta

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=meta, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()
