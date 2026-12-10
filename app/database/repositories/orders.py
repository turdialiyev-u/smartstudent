from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.models import GeneratedFile, Order, Payment, UsageLimit

FREE_ACTIVE = ("queued", "generating")


async def get_usage(session: AsyncSession, user_id: int) -> UsageLimit:
    row = await session.scalar(select(UsageLimit).where(UsageLimit.user_id == user_id))
    if row is None:
        row = UsageLimit(user_id=user_id, free_used=0)
        session.add(row)
        await session.flush()
    return row


async def free_left(session: AsyncSession, user_id: int, limit: int) -> int:
    """Qolgan bepul imkoniyat: limit - muvaffaqiyatli ishlatilgan - hozir bajarilayotgan bepul buyurtmalar."""
    used = (await get_usage(session, user_id)).free_used
    active = await session.scalar(select(func.count()).select_from(Order).where(
        Order.user_id == user_id, Order.is_free.is_(True), Order.status.in_(FREE_ACTIVE))) or 0
    return max(0, limit - used - active)


async def get_by_public(session: AsyncSession, public_id: str, user_id: int | None = None) -> Order | None:
    q = select(Order).where(Order.public_id == public_id)
    if user_id is not None:
        q = q.where(Order.user_id == user_id)
    return await session.scalar(q)


async def list_for_user(session: AsyncSession, user_id: int, limit: int = 10) -> list[Order]:
    return list((await session.scalars(select(Order).where(Order.user_id == user_id).order_by(Order.id.desc()).limit(limit))).all())


async def files_of(session: AsyncSession, order_id: int) -> list[GeneratedFile]:
    return list((await session.scalars(select(GeneratedFile).where(GeneratedFile.order_id == order_id).order_by(GeneratedFile.id))).all())


async def payment_of(session: AsyncSession, order_id: int) -> Payment | None:
    return await session.scalar(select(Payment).where(Payment.order_id == order_id).order_by(Payment.id.desc()))


async def paid_total(session: AsyncSession, user_id: int) -> tuple[int, int]:
    row = (await session.execute(select(func.count(Payment.id), func.coalesce(func.sum(Payment.amount), 0))
                                 .join(Order, Order.id == Payment.order_id)
                                 .where(Order.user_id == user_id, Payment.status == "paid"))).one()
    return int(row[0]), int(row[1])
