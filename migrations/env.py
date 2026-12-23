
from logging.config import fileConfig

from alembic import context

from document_agent.database.database import create_database_engine
from document_agent.database.db_models import Base,UserModel,DocumentModel
from document_agent.database.document_chunk import DocumentChunk
from document_agent.database.document_field import DocumentField

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Connect Alembic to our SQLAlchemy models.
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations without opening a database connection."""

    engine = create_database_engine()

    try:
        url = engine.url.render_as_string(hide_password=False)

        context.configure(
            url=url,
            target_metadata=target_metadata,
            literal_binds=True,
            dialect_opts={"paramstyle": "named"},
            compare_type=True,
            compare_server_default=True,
        )

        with context.begin_transaction():
            context.run_migrations()

    finally:
        engine.dispose()


def run_migrations_online() -> None:
    """Run migrations using a live database connection."""

    engine = create_database_engine()

    try:
        with engine.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                compare_type=True,
                compare_server_default=True,
            )

            with context.begin_transaction():
                context.run_migrations()

    finally:
        engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
