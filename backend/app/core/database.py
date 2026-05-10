"""
Async SQLAlchemy database engine and session management.

Uses asyncpg for PostgreSQL async operations.
"""

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings

settings = get_settings()

# Create async engine
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    pool_size=20,
    max_overflow=10,
    pool_pre_ping=True,
)

# Session factory
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """SQLAlchemy declarative base for all models."""
    pass


async def get_db() -> AsyncSession:
    """
    FastAPI dependency that yields a database session.
    Automatically closes when the request completes.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db():
    """Create all tables — used for development only."""
    from sqlalchemy import text
    async with engine.begin() as conn:
        # Create any tables that do not exist yet
        await conn.run_sync(Base.metadata.create_all)
        
        # Safe migration: add knowledge_base_id to documents table if it doesn't exist
        try:
            await conn.execute(text(
                "ALTER TABLE documents ADD COLUMN IF NOT EXISTS knowledge_base_id UUID "
                "REFERENCES knowledge_bases(id) ON DELETE SET NULL"
            ))
        except Exception as e:
            # Ignored if table doesn't exist yet, or other temporary startup state
            pass
