import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from app.core.config import Settings
from app.database.base import Base
from app.database import models  # noqa: F401
from app.database.session import make_engine, make_sessionmaker

ADMIN = 777


@pytest.fixture
def run_db(tmp_path):
    """Test uchun alohida SQLite baza va sozlamalar (haqiqiy .env ishlatilmaydi)."""
    def runner(scenario, **kw):
        async def go():
            engine = make_engine(f"sqlite+aiosqlite:///{tmp_path}/test.db")
            async with engine.begin() as c:
                await c.run_sync(Base.metadata.create_all)
            settings = Settings(_env_file=None, generated_dir=str(tmp_path / "gen"), admin_id=ADMIN, **kw)
            try:
                return await scenario(make_sessionmaker(engine), settings)
            finally:
                await engine.dispose()
        return asyncio.run(go())
    return runner


def tg_user(uid=1, name="Ali", username="ali"):
    return SimpleNamespace(id=uid, first_name=name, username=username)


def fake_msg(text, uid=1):
    return SimpleNamespace(text=text, from_user=tg_user(uid), answer=AsyncMock())


def fake_cb(data, uid=1):
    return SimpleNamespace(data=data, from_user=tg_user(uid), answer=AsyncMock(), message=SimpleNamespace(answer=AsyncMock()))


def fsm(uid=1):
    return FSMContext(MemoryStorage(), StorageKey(bot_id=1, chat_id=uid, user_id=uid))


def sent(bot, chat=None):
    out = [(c.args[0], c.args[1]) for c in bot.send_message.call_args_list]
    return [x for x in out if chat is None or x[0] == chat]
