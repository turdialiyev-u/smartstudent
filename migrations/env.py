import asyncio
import os
from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine
from app.core.config import Settings
from app.database.base import Base
import app.database.models  # noqa: F401  (modellarni ro'yxatdan o'tkazish)

url = os.environ.get("DATABASE_URL") or Settings().database_url
target_metadata = Base.metadata


def _run(connection):
    context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


async def _online():
    engine = create_async_engine(url)
    async with engine.connect() as conn:
        await conn.run_sync(_run)
    await engine.dispose()


if context.is_offline_mode():
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    asyncio.run(_online())
