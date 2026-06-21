import asyncio
from logging.config import fileConfig
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config
from alembic import context

from shared.database.base import Base
from shared.models import (
    Genre,
    Media,
    UserInteraction,
)
from shared.database.config import get_settings


# 1. Defina o include_object PRIMEIRO
def include_object(object, name, type_, reflected, compare_to):
    # Ignora tabelas que não estão no schema public (como as do Supabase/Postgres interno)
    if type_ == "table" and object.schema is not None and object.schema != "public":
        return False

    # NÃO cria nem altera os ENUMs que já existem
    if type_ == "type" and name in [
        "media_type",
        "interaction_status",
    ]:
        return False

    # Ignora índices ou funções que venham do schema de extensões
    if type_ == "index" and object.info.get("skip_autogenerate"):
        return False

    return True


config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    settings = get_settings()
    url = (
        settings.db.url.get_secret_value().replace(
            "postgresql://", "postgresql+asyncpg://"
        )
        + "?options=-csearch_path%3Dpublic,extensions"
    )
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        include_object=include_object,
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        include_object=include_object,
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    # Use URL from config if set (e.g., during tests), otherwise fall back to settings
    url = (config.get_main_option("sqlalchemy.url") or "").strip().strip('"')
    if not url:
        settings = get_settings()
        url = settings.db.url.get_secret_value().replace(
            "postgresql://", "postgresql+asyncpg://"
        )
    
    # Ensure URL uses asyncpg for online migrations
    if "asyncpg" not in url:
        if "+" in url.split("://")[0]:
            # Has another driver, replace it
            prefix = url.split("://")[0].split("+")[0]
            url = f"{prefix}+asyncpg://{url.split('://')[1]}"
        else:
            url = url.replace("postgresql://", "postgresql+asyncpg://")

    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = url

    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        connect_args={"server_settings": {"search_path": "public,extensions"}},
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
