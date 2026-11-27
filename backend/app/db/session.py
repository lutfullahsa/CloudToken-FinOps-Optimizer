import os
from uuid import UUID
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy import text

load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@localhost:5432/cloudtoken_finops"
)

engine = create_async_engine(
    DATABASE_URL,
    echo=False,
    pool_pre_ping=True,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


@asynccontextmanager
async def get_tenant_db_session(tenant_id: UUID) -> AsyncGenerator[AsyncSession, None]:
    """
    PostgreSQL Row-Level Security (RLS) için tenant_id'yi transaction bazlı izole eden async session.
    """
    async with AsyncSessionLocal() as session:
        async with session.begin():
            # asyncpg uyumlu güvenli transaction-local RLS ayarı (is_local=True)
            await session.execute(
                text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
                {"tenant_id": str(tenant_id)}
            )
            yield session
