from __future__ import annotations

from app.core.config import get_settings

import secrets
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.base import utcnow
from app.database.models import (
    Order,
    Payment,
    PaymentCard,
    CardTransaction,
)


@dataclass
class ManualPaymentResult:
    ok: bool
    reason: str = ""
    order: Order | None = None


async def start_manual_payment(
    session: AsyncSession,
    order: Order,
    card_id: int | None = None,
) -> Payment:
    """Buyurtma uchun qo'lda to'lov yozuvini yaratadi."""

    if (
        order.status != "awaiting_payment"
        or order.is_free
        or order.price <= 0
    ):
        raise ValueError("Buyurtma to'lov uchun mos emas.")

    existing = await session.scalar(
        select(Payment)
        .where(Payment.order_id == order.id)
        .order_by(Payment.id.desc())
        .with_for_update()
    )

    if existing:
        if (
            existing.provider != "manual"
            or existing.amount != order.price
        ):
            raise ValueError(
                "Buyurtma uchun boshqa to'lov mavjud."
            )

        if existing.card_id is not None:
            if card_id is not None and existing.card_id != card_id:
                raise ValueError(
                    "To'lov boshqa kartaga bog'langan."
                )
            return existing

        if existing.status != "pending":
            raise ValueError(
                "Karta tanlash uchun to'lov holati mos emas."
            )

        if card_id is None:
            raise ValueError("Faol kartani tanlang.")

        card = await session.get(PaymentCard, card_id)

        if card is None or not card.is_active:
            raise ValueError("Tanlangan karta faol emas.")

        existing.card_id = card.id
        session.add(existing)
        await session.commit()
        return existing

    if card_id is None:
        raise ValueError("Faol kartani tanlang.")

    card = await session.get(PaymentCard, card_id)

    if card is None or not card.is_active:
        raise ValueError("Tanlangan karta faol emas.")

    payment = Payment(
        order_id=order.id,
        card_id=card.id,
        provider="manual",
        external_id="MAN-" + secrets.token_hex(12),
        pay_url="",
        amount=order.price,
        status="pending",
    )

    session.add(payment)
    await session.commit()
    await session.refresh(payment)

    return payment


async def submit_receipt(
    session: AsyncSession,
    payment_id: int,
    user_id: int,
    file_id: str,
) -> ManualPaymentResult:
    """Foydalanuvchi chekini tekshiruvga yuboradi."""

    payment = await session.scalar(
        select(Payment)
        .where(Payment.id == payment_id)
        .with_for_update()
    )

    if payment is None or payment.provider != "manual":
        return ManualPaymentResult(
            False, "payment_not_found"
        )

    order = await session.get(Order, payment.order_id)

    if order is None or order.user_id != user_id:
        return ManualPaymentResult(
            False, "access_denied"
        )

    if payment.status not in (
            "pending",
            "rejected",
            "receipt_needed",
    ):
        return ManualPaymentResult(
            False, "invalid_order_status"
        )

    if payment.status not in (
            "pending",
            "rejected",
            "receipt_needed",
    ):
        return ManualPaymentResult(
            False, "already_submitted"
        )

    if payment.card_id is None:
        return ManualPaymentResult(
            False, "card_not_selected"
        )

    if not file_id or len(file_id) > 512:
        return ManualPaymentResult(
            False, "invalid_receipt"
        )

    payment.receipt_file_id = file_id
    payment.status = "under_review"
    payment.rejection_reason = None
    payment.reviewed_by = None
    payment.reviewed_at = None

    session.add(payment)
    await session.commit()

    return ManualPaymentResult(
        True, order=order
    )


async def review_manual_payment(
    session: AsyncSession,
    payment_id: int,
    admin_telegram_id: int,
    approved: bool,
    *,
    admin_authorized: bool = False,
    reason: str = "",
    final_rejection: bool = False,
) -> ManualPaymentResult:
    """Vakolatli admin to'lovni tasdiqlaydi yoki rad etadi."""

    if not admin_authorized:
        return ManualPaymentResult(
            False, "access_denied"
        )

    payment = await session.scalar(
        select(Payment)
        .where(Payment.id == payment_id)
        .with_for_update()
    )

    if payment is None or payment.provider != "manual":
        return ManualPaymentResult(
            False, "payment_not_found"
        )

    order = await session.scalar(
        select(Order)
        .where(Order.id == payment.order_id)
        .with_for_update()
    )

    if order is None:
        return ManualPaymentResult(
            False, "order_not_found"
        )

    if payment.status != "under_review":
        return ManualPaymentResult(
            False, "not_under_review"
        )

    if (
        order.status != "awaiting_payment"
        or payment.amount != order.price
        or payment.amount <= 0
    ):
        return ManualPaymentResult(
            False, "order_mismatch"
        )

    if not payment.receipt_file_id:
        return ManualPaymentResult(
            False, "receipt_missing"
        )

    if payment.card_id is None:
        return ManualPaymentResult(
            False, "card_not_selected"
        )

    card = await session.get(
        PaymentCard,
        payment.card_id,
    )

    if card is None:
        return ManualPaymentResult(
            False, "card_not_found"
        )

    payment.reviewed_by = admin_telegram_id
    payment.reviewed_at = utcnow()

    
    if approved:
        settings = get_settings()

        if settings.test_mode:
            from sqlalchemy.engine import make_url

            if card.card_number != "0000000000000000":
                raise RuntimeError("XAVF: TEST uchun haqiqiy karta tanlangan")
            if make_url(settings.database_url).database != "smartstudent_test":
                raise RuntimeError(
                    "XAVF: Test rejimida noto'g'ri baza!"
                )

            # TEST: haqiqiy daromad yozilmaydi.
            payment.status = "paid"
            payment.paid_at = utcnow()
            order.status = "queued"

        else:
            existing_income = await session.scalar(
                select(CardTransaction).where(
                    CardTransaction.payment_id == payment.id
                )
            )

            if existing_income is not None:
                return ManualPaymentResult(
                    False, "income_already_recorded"
                )

            transaction = CardTransaction(
                card_id=card.id,
                kind="income",
                amount=payment.amount,
                payment_id=payment.id,
                created_by=admin_telegram_id,
                note=f"Buyurtma: {order.public_id}",
            )
            session.add(transaction)

            payment.status = "paid"
            payment.paid_at = utcnow()
            order.status = "queued"




    else:
        if final_rejection:
            payment.status = "final_rejected"
        else:
            payment.status = "rejected"
        payment.rejection_reason = (
                reason[:500] or "To'lov tasdiqlanmadi."
        )

    session.add(payment)
    session.add(order)

    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        return ManualPaymentResult(
            False, "duplicate_payment"
        )
    except Exception:
        await session.rollback()
        raise

    return ManualPaymentResult(
        True, order=order
    )


async def request_new_receipt(
    session: AsyncSession,
    payment_id: int,
    admin_telegram_id: int,
    *,
    admin_authorized: bool = False,
) -> ManualPaymentResult:
    """Admin foydalanuvchidan chekni qayta so'raydi."""

    if not admin_authorized:
        return ManualPaymentResult(False, "access_denied")

    payment = await session.scalar(
        select(Payment)
        .where(Payment.id == payment_id)
        .with_for_update()
    )

    if payment is None or payment.provider != "manual":
        return ManualPaymentResult(False, "payment_not_found")

    order = await session.scalar(
        select(Order)
        .where(Order.id == payment.order_id)
        .with_for_update()
    )

    if order is None:
        return ManualPaymentResult(False, "order_not_found")

    if order.status != "awaiting_payment":
        return ManualPaymentResult(False, "invalid_order_status")

    if payment.status != "under_review":
        return ManualPaymentResult(False, "not_under_review")

    if payment.receipt_retry_count >= 3:
        return ManualPaymentResult(False, "retry_limit_reached")

    payment.receipt_retry_count += 1
    payment.status = "receipt_needed"
    payment.receipt_file_id = None
    payment.reviewed_by = admin_telegram_id
    payment.reviewed_at = utcnow()
    payment.rejection_reason = (
        "Chekni qayta yuborish talab qilindi."
    )

    session.add(payment)
    await session.commit()

    return ManualPaymentResult(True, order=order)
