from datetime import timedelta
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.base import utcnow
from app.database.models import AdminLog, Order, Payment, SupportMessage, User


async def log_event(session: AsyncSession, kind: str, details: str) -> None:
    session.add(AdminLog(kind=kind, details=details[:2000]))
    await session.commit()


async def recent_logs(session: AsyncSession, kind: str, limit: int = 10) -> list[AdminLog]:
    return list((await session.scalars(select(AdminLog).where(AdminLog.kind == kind).order_by(AdminLog.id.desc()).limit(limit))).all())


async def add_support(session: AsyncSession, user_id: int, direction: str, text: str) -> SupportMessage:
    m = SupportMessage(user_id=user_id, direction=direction, text=text[:2000], answered=direction == "admin")
    session.add(m)
    await session.commit()
    return m


async def mark_answered(session: AsyncSession, user_id: int) -> None:
    await session.execute(update(SupportMessage).where(SupportMessage.user_id == user_id, SupportMessage.direction == "user").values(answered=True))
    await session.commit()


async def open_requests(session: AsyncSession, limit: int = 10) -> list[tuple[SupportMessage, User]]:
    rows = await session.execute(select(SupportMessage, User).join(User, User.id == SupportMessage.user_id)
                                 .where(SupportMessage.direction == "user", SupportMessage.answered.is_(False))
                                 .order_by(SupportMessage.id.desc()).limit(limit))
    return [(m, u) for m, u in rows.all()]


async def collect_stats(session: AsyncSession) -> dict:
    now = utcnow()
    cnt = lambda q: session.scalar(q)
    d1, d7 = now - timedelta(days=1), now - timedelta(days=7)
    users = select(func.count()).select_from(User)
    orders = select(func.count()).select_from(Order)
    pays = select(func.count(Payment.id), func.coalesce(func.sum(Payment.amount), 0)).where(Payment.status == "paid")
    p_count, p_sum = (await session.execute(pays)).one()
    return dict(
        users=await cnt(users), new_24h=await cnt(users.where(User.registered_at >= d1)),
        new_7d=await cnt(users.where(User.registered_at >= d7)), active_7d=await cnt(users.where(User.last_active_at >= d7)),
        orders=await cnt(orders), done=await cnt(orders.where(Order.status == "done")),
        failed=await cnt(orders.where(Order.status == "failed")), awaiting=await cnt(orders.where(Order.status == "awaiting_payment")),
        free_orders=await cnt(orders.where(Order.is_free.is_(True), Order.status == "done")),
        paid_count=int(p_count), paid_sum=int(p_sum))
