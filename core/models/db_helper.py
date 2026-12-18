from typing import AsyncGenerator
import sys
from sqlalchemy.ext.asyncio import (
    create_async_engine, 
    async_sessionmaker,
    async_scoped_session,
    AsyncEngine, 
    AsyncSession,
)

from core.config import settings
from .base import Base

# https://docs.sqlalchemy.org/en/21/orm/extensions/asyncio.html
# https://docs.sqlalchemy.org/en/21/core/engines.html
class DatabaseHelper:
    """
        - echo: If True, logs all statements 
        - echo_pool: If True, logs connections pool (checkout/checkins)
    """
    def __init__(
            self, 
            url:str, 
            echo: bool = False, 
            echo_pool: bool = False
        ) -> None:
        self.engine: AsyncEngine =  create_async_engine(
            url=url, 
            echo=echo, 
            echo_pool=echo_pool,
            # Keep bound values (emails, phones, ...) out of exception messages and logs
            hide_parameters=True,
        )
        self.session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
            bind=self.engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False
        )

    async def initialize_models(self) -> None:
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def dispose(self) -> None:
        await self.engine.dispose()

    async def session_getter(self) -> AsyncGenerator[AsyncSession, None]:
        async with self.session_factory() as session:
            try:
                yield session
            finally:
                exc_type, exc_val, exc_tb = sys.exc_info()

                if any([exc_type, exc_val, exc_tb]):
                    await session.rollback()
                else:
                    await session.commit()

                await session.close()

db_helper = DatabaseHelper(
    url=str(settings.db.url), 
    echo=settings.db.echo,
    echo_pool=settings.db.echo_pool
)
