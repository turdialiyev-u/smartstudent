from __future__ import annotations
import logging
from dataclasses import dataclass
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import Settings
from app.database.base import utcnow
from app.database.models import Order, Payment
from .base import PaymentProvider
from .mock import MockPaymentProvider

log = logging.getLogger(__name__)


@dataclass
class CallbackResult:
    ok: bool
    reason: str = ""
    order: Order | None = None


def get_payment_provider(settings: Settings) -> PaymentProvider | None:
    if settings.payment_provider.lower() == "mock":
        return MockPaymentProvider(settings.mock_payment_secret)
    log.warning("'%s' to'lov provayderi hali ulanmagan: pullik buyurtmalar o'chirilgan", settings.payment_provider)
    return None


class PaymentService:
    def __init__(self, provider: PaymentProvider | None):
        self.provider = provider

    @property
    def available(self) -> bool:
        return self.provider is not None

    @property
    def can_simulate(self) -> bool:
        return bool(self.provider and self.provider.supports_simulation)

    async def start(self, session: AsyncSession, order: Order) -> Payment:
        intent = await self.provider.create_payment(order.public_id, order.price)
        p = Payment(order_id=order.id, provider=self.provider.name, external_id=intent.external_id,
                    pay_url=intent.pay_url, amount=order.price, status="pending")
        session.add(p)
        await session.commit()
        return p

    def simulate_callback(self, payment: Payment, order: Order) -> dict:
        return self.provider.build_callback(payment.external_id, order.public_id, payment.amount)

    async def process_callback(self, session: AsyncSession, payload: dict) -> CallbackResult:
        """Faqat server tomonida tekshirilgan to'lov muvaffaqiyatli hisoblanadi; takroriy callback hisobga olinmaydi."""
        if not self.provider or not self.provider.verify_callback(payload):
            return CallbackResult(False, "bad_signature")
        pay = await session.scalar(select(Payment).where(Payment.external_id == str(payload["external_id"])))
        if pay is None:
            return CallbackResult(False, "unknown_payment")
        order = await session.get(Order, pay.order_id)
        if order is None or order.public_id != str(payload["order_id"]):
            return CallbackResult(False, "order_mismatch")
        if int(payload["amount"]) != pay.amount or pay.amount != order.price:
            return CallbackResult(False, "amount_mismatch")
        res = await session.execute(update(Payment).where(Payment.id == pay.id, Payment.status == "pending")
                                    .values(status="paid", paid_at=utcnow()))
        if res.rowcount != 1:
            await session.rollback()
            return CallbackResult(False, "already_paid", order)
        if order.status == "awaiting_payment":
            order.status = "queued"
            session.add(order)
        await session.commit()
        return CallbackResult(True, "", order)
