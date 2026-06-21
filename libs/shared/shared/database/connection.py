import re
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any, TypeVar

from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from .config import get_settings

T = TypeVar("T", bound=BaseModel)

_IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_QUALIFIED_RPC_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)?$")


class DatabaseManager:
    """Gerencia engine, sessões e verificações de conectividade do banco."""

    _instance: "DatabaseManager | None" = None
    _engine: AsyncEngine | None = None
    _session_factory: async_sessionmaker[AsyncSession] | None = None

    def __new__(cls) -> "DatabaseManager":
        """Cria um singleton lazily inicializado com engine e session factory."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            settings = get_settings()

            # Construção da URL
            raw_url = settings.db.url.get_secret_value()
            db_url = raw_url.replace("postgresql://", "postgresql+asyncpg://")

            # Configuração do Engine
            cls._engine = create_async_engine(
                db_url,
                echo=False,
                pool_size=10,
                max_overflow=20,
                pool_pre_ping=True,
                pool_recycle=3600,
                query_cache_size=1200,
                connect_args={"server_settings": {"search_path": "public,extensions"}},
            )

            # Configuração da Factory
            cls._session_factory = async_sessionmaker(
                bind=cls._engine,
                class_=AsyncSession,
                expire_on_commit=False,
                autoflush=False,
            )
        return cls._instance

    @property
    def session_factory(self) -> async_sessionmaker[AsyncSession]:
        """Retorna a fábrica de sessões assíncronas já inicializada."""
        if not self._session_factory:
            msg = "DatabaseManager não foi inicializado corretamente."
            raise RuntimeError(msg)
        return self._session_factory

    @asynccontextmanager
    async def get_session(self) -> AsyncGenerator[AsyncSession]:
        """Fornece uma sessão transacional com commit/rollback automático."""
        async with self.session_factory() as session:
            try:
                await session.connection()
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise
            finally:
                await session.close()

    async def run_rpc(
        self,
        procedure_name: str,
        params: dict[str, Any] | None = None,
        response_model: type[T] | None = None,
    ) -> T | list[T] | list[dict[str, Any]] | None:
        """Executa uma função no Postgres (RPC) de forma assíncrona."""
        params = params or {}
        if not _QUALIFIED_RPC_RE.fullmatch(procedure_name):
            msg = f"Invalid procedure_name: {procedure_name}"
            raise ValueError(msg)
        for param_name in params:
            if not _IDENTIFIER_RE.fullmatch(param_name):
                msg = f"Invalid parameter name: {param_name}"
                raise ValueError(msg)
        param_str = ", ".join([f":{k}" for k in params])
        query = text(f"SELECT * FROM {procedure_name}({param_str})")

        async with self.get_session() as session:
            result = await session.execute(query, params)
            rows = result.all()

            if not rows:
                return None
            data = [dict(row._mapping) for row in rows]
            if response_model:
                parsed = [response_model(**row) for row in data]
                return parsed if len(parsed) > 1 else parsed[0]
            return data

    async def close(self) -> None:
        """Fecha o pool de conexões."""
        if self._engine:
            await self._engine.dispose()

    async def check_connection(self) -> Exception | None:
        """Verifica se a conexão com o banco de dados está saudável."""
        try:
            async with self.get_session() as session:
                await session.execute(text("SELECT 1"))
        except Exception as e:  # noqa: BLE001
            return e
        else:
            return None

    async def get_check_metrics(self) -> dict[str, Any]:
        """Obtém métricas de saúde do banco de dados."""
        metrics = {}
        try:
            async with self.get_session() as session:
                result = await session.execute(
                    text(
                        """
                    SELECT 
                        (SELECT COUNT(*) FROM medias) as media_count,
                        (SELECT COUNT(*) FROM user_interactions) as interaction_count
                """
                    )
                )
                row = result.first()
                metrics["media_count"] = row.media_count if row else 0
                metrics["interaction_count"] = row.interaction_count if row else 0
                metrics["engine_configured"] = self._engine is not None
                metrics["connection_available"] = True
        except Exception as e:  # noqa: BLE001
            metrics["connection_available"] = False
            metrics["error"] = str(e)
        return metrics


db_manager = DatabaseManager()
