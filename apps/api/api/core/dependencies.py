from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession

from shared.database.connection import db_manager


async def get_db_session() -> AsyncGenerator[AsyncSession]:
    """Yield a transactional async database session for request-scoped dependencies."""
    async with db_manager.get_session() as session:
        yield session
