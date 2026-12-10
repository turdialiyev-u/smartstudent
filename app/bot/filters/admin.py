from aiogram.filters import BaseFilter
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select

from app.core.config import Settings
from app.database.models import BotAdmin


class IsOwner(BaseFilter):
    """Faqat asosiy bot egasi."""

    async def __call__(
        self,
        event: Message | CallbackQuery,
        settings: Settings,
    ) -> bool:
        tg = event.from_user
        return bool(
            tg
            and settings.admin_id
            and tg.id == settings.admin_id
        )


class IsAdmin(BaseFilter):
    """Owner yoki bazada ro'yxatdan o'tgan administrator."""

    async def __call__(
        self,
        event: Message | CallbackQuery,
        settings: Settings,
        session=None,
    ) -> bool:
        tg = event.from_user

        if tg is None:
            return False

        if settings.admin_id and tg.id == settings.admin_id:
            return True

        if session is None:
            return False

        admin_id = await session.scalar(
            select(BotAdmin.id).where(
                BotAdmin.telegram_id == tg.id
            )
        )

        return admin_id is not None

