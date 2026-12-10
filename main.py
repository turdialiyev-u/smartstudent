
import asyncio
import logging

from aiogram import Bot
from sqlalchemy import inspect

from app.bot.setup import build_dispatcher
from app.core.config import get_settings
from app.database.base import Base
from app.database.models import User  # noqa: F401
from app.database.session import make_engine, make_sessionmaker
from app.services.ai.factory import get_ai_provider
from app.services.ai.monitor import AIMonitor
from app.services.orders import recover_stuck_orders
from app.utils.logging import setup_logging


async def main() -> None:
    s = get_settings()

    setup_logging([
        s.bot_token,
        s.openai_api_key,
        s.gemini_api_key,
        s.mock_payment_secret,
    ])

    log = logging.getLogger("smartstudent")

    if not s.bot_token:
        raise SystemExit(
            "BOT_TOKEN topilmadi. .env faylini tekshiring."
        )

    engine = make_engine(s.database_url)

    if s.auto_create_tables:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async with engine.connect() as conn:
        if not await conn.run_sync(
            lambda c: inspect(c).has_table("users")
        ):
            raise SystemExit(
                "Jadvallar yo'q. Avval alembic upgrade head bajaring."
            )

    sm = make_sessionmaker(engine)

    async with sm() as session:
        if n := await recover_stuck_orders(session):
            log.warning(
                "Yarim qolgan %s ta buyurtma 'failed' qilindi",
                n,
            )

    bot = Bot(token=s.bot_token)

    # AI monitoring: asosiy va qo'shimcha administratorlar
    monitor = AIMonitor(
        bot=bot,
        sessionmaker=sm,
        admin_id=s.admin_id,
    )

    # OpenAI + Gemini + monitoring
    ai = get_ai_provider(s, monitor=monitor)

    log.info(
        "AI provider: %s (demo=%s) | to'lov: %s | admin: %s",
        ai.name,
        ai.is_demo,
        s.payment_provider,
        "bor" if s.admin_id else "yo'q",
    )

    dp = build_dispatcher(s, sm, ai)

    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
