
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.base import utcnow
from app.database.models import OwnerChat, OwnerChatMessage


async def get_active_chat(
    session: AsyncSession,
    user_id: int,
) -> OwnerChat | None:
    """Foydalanuvchining faol shaxsiy chatini topish."""
    result = await session.scalars(
        select(OwnerChat)
        .where(
            OwnerChat.user_id == user_id,
            OwnerChat.is_active.is_(True),
        )
        .order_by(OwnerChat.id.desc())
    )
    return result.first()


async def get_chat_by_id(
    session: AsyncSession,
    chat_id: int,
) -> OwnerChat | None:
    return await session.get(OwnerChat, chat_id)


async def start_chat(
    session: AsyncSession,
    user_id: int,
    owner_telegram_id: int,
) -> OwnerChat:
    """Owner tomonidan suhbat boshlash."""
    existing = await get_active_chat(session, user_id)

    if existing:
        if existing.owner_telegram_id != owner_telegram_id:
            raise PermissionError(
                "Bu suhbat boshqa Owner hisobiga tegishli."
            )
        return existing

    chat = OwnerChat(
        user_id=user_id,
        owner_telegram_id=owner_telegram_id,
        is_active=True,
    )

    session.add(chat)
    await session.flush()

    return chat


async def save_message(
    session: AsyncSession,
    chat_id: int,
    direction: str,
    content_type: str,
    text: str | None = None,
    telegram_message_id: int | None = None,
) -> OwnerChatMessage:
    """Shaxsiy chat xabarini saqlash."""
    if direction not in {"owner", "user"}:
        raise ValueError("Xabar yo'nalishi noto'g'ri.")

    message = OwnerChatMessage(
        chat_id=chat_id,
        direction=direction,
        content_type=content_type,
        text=text,
        telegram_message_id=telegram_message_id,
    )

    session.add(message)
    await session.flush()

    return message


async def close_chat(
    session: AsyncSession,
    chat_id: int,
    owner_telegram_id: int,
) -> bool:
    """Suhbatni faqat uni boshlagan Owner yakunlaydi."""
    chat = await get_chat_by_id(session, chat_id)

    if not chat:
        return False

    if chat.owner_telegram_id != owner_telegram_id:
        raise PermissionError(
            "Bu suhbatni yakunlashga ruxsat yo'q."
        )

    if not chat.is_active:
        return False

    chat.is_active = False
    chat.closed_at = utcnow()

    await session.flush()
    return True


async def list_active_chats(
    session: AsyncSession,
    owner_telegram_id: int,
) -> list[OwnerChat]:
    """Ownerning barcha faol suhbatlari."""
    result = await session.scalars(
        select(OwnerChat)
        .where(
            OwnerChat.owner_telegram_id == owner_telegram_id,
            OwnerChat.is_active.is_(True),
        )
        .order_by(OwnerChat.id.desc())
    )
    return list(result.all())
