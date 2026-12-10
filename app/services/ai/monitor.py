
from __future__ import annotations

import logging
import time

from aiogram import Bot
from sqlalchemy import select

from app.database.models import BotAdmin

log = logging.getLogger(__name__)


def is_limit_error(error: Exception) -> bool:
    """API limit yoki balans muammosini aniqlash."""
    details = (
        type(error).__name__ + " " + str(error)
    ).lower()

    return any(
        item in details
        for item in (
            "429",
            "quota",
            "rate limit",
            "resource_exhausted",
            "insufficient_quota",
            "billing",
            "balance",
        )
    )


class AIMonitor:
    """AI muammolari haqida faqat administratorlarga xabar."""

    def __init__(
        self,
        bot: Bot,
        sessionmaker,
        admin_id: int | None,
    ):
        self.bot = bot
        self.sessionmaker = sessionmaker
        self.admin_id = admin_id
        self.last_alert: dict[str, float] = {}
        self.cooldown = 1800

    async def send_alert(self, key: str, message: str) -> None:
        now = time.monotonic()

        if now - self.last_alert.get(
            key, -float("inf")
        ) < self.cooldown:
            return

        recipients = set()

        if self.admin_id:
            recipients.add(self.admin_id)

        try:
            async with self.sessionmaker() as session:
                result = await session.scalars(
                    select(BotAdmin.telegram_id)
                )
                recipients.update(result.all())
        except Exception:
            log.exception(
                "Administratorlarni olishda xatolik"
            )

        if not recipients:
            return

        sent = False

        for telegram_id in recipients:
            try:
                await self.bot.send_message(
                    chat_id=telegram_id,
                    text=message[:4000],
                )
                sent = True
            except Exception:
                log.warning(
                    "AI xabari yuborilmadi: %s",
                    telegram_id,
                )

        if sent:
            self.last_alert[key] = now

    async def primary_failed(
        self,
        provider: str,
        fallback: str,
        error: Exception,
    ) -> None:
        if is_limit_error(error):
            message = (
                "⚠️ SmartStudent — AI limit ogohlantirishi\n\n"
                f"{provider}: Limit yoki balans muammosi.\n"
                f"{fallback}: Zaxira AI'ga o'tilmoqda.\n\n"
                "Zaxira AI natijasi hali tasdiqlanmagan."
            )
            key = f"primary_limit:{provider}"
        else:
            message = (
                "⚠️ SmartStudent — AI xatoligi\n\n"
                f"{provider}: Generatsiya bajarilmadi.\n"
                f"{fallback}: Zaxira AI'ga o'tilmoqda.\n"
                f"Xato turi: {type(error).__name__}"
            )
            key = f"primary_error:{provider}"

        await self.send_alert(key, message)

    async def both_failed(
        self,
        primary: str,
        fallback: str,
        primary_error: Exception,
        fallback_error: Exception,
    ) -> None:
        both_limited = (
            is_limit_error(primary_error)
            and is_limit_error(fallback_error)
        )

        if both_limited:
            message = (
                "🚨 SmartStudent — JIDDIY OGOHLANTIRISH\n\n"
                f"{primary} va {fallback} API limit yoki "
                "balans muammosiga uchradi.\n\n"
                "Ikkala AI ham generatsiyani bajara olmadi."
            )
            key = "both_limit"
        else:
            message = (
                "🚨 SmartStudent — JIDDIY AI XATOLIGI\n\n"
                f"{primary}: {type(primary_error).__name__}\n"
                f"{fallback}: {type(fallback_error).__name__}\n\n"
                "Ikkala AI ham generatsiyani bajara olmadi."
            )
            key = "both_error"

        await self.send_alert(key, message)
