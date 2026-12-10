from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.base import utcnow
from app.database.models import UsageLimit, User


async def get_by_tg(session: AsyncSession, tg_id: int) -> User | None:
    return await session.scalar(select(User).where(User.telegram_id == tg_id))


async def register(session: AsyncSession, tg_id: int, first_name: str, username: str | None, language: str) -> tuple[User, bool]:
    """(user, created). Qayta chaqirilsa ikkinchi marta ro'yxatdan o'tkazmaydi."""
    user = await get_by_tg(session, tg_id)
    if user:
        return user, False
    user = User(telegram_id=tg_id, first_name=(first_name or "")[:128], username=(username or None), language=language)
    session.add(user)
    try:
        await session.flush()
        session.add(UsageLimit(user_id=user.id, free_used=0))
        await session.commit()
    except IntegrityError:
        await session.rollback()
        return await get_by_tg(session, tg_id), False
    return user, True


async def set_language(session: AsyncSession, user: User, language: str) -> None:
    user.language = language
    session.add(user)
    await session.commit()


async def touch(session: AsyncSession, user: User) -> None:
    user.last_active_at = utcnow()
    session.add(user)
    await session.commit()


async def list_users(session: AsyncSession, offset: int, limit: int) -> list[User]:
    return list((await session.scalars(select(User).order_by(User.id.desc()).offset(offset).limit(limit))).all())


async def count_users(session: AsyncSession) -> int:
    return await session.scalar(select(func.count()).select_from(User)) or 0


async def all_telegram_ids(session: AsyncSession) -> list[int]:
    return list((await session.scalars(select(User.telegram_id))).all())
