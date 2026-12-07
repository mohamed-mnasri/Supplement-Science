"""Alembic environment: connects with the URL from supsci.config and runs migrations."""

from alembic import context
from sqlalchemy import create_engine, pool

from supsci.config import get_settings

target_metadata = None  # tables are added as explicit migrations from M2 onwards


def run_migrations_offline() -> None:
    context.configure(url=get_settings().database_url, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(get_settings().database_url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
