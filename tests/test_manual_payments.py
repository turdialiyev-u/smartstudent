
import pytest

from app.bot.filters.admin import IsAdmin
from app.database.models import BotAdmin
from tests.conftest import ADMIN, fake_cb


def test_only_owner_and_admin_can_review(run_db):
    """Faqat Owner va bazadagi adminlarga ruxsat beriladi."""

    async def scenario(sm, settings):
        admin_filter = IsAdmin()

        async with sm() as session:
            # Oddiy foydalanuvchi
            ordinary = fake_cb("manual:approve:1", uid=123)

            allowed = await admin_filter(
                ordinary,
                settings=settings,
                session=session,
            )

            assert allowed is False

            # Owner
            owner = fake_cb("manual:approve:1", uid=ADMIN)

            allowed = await admin_filter(
                owner,
                settings=settings,
                session=session,
            )

            assert allowed is True

            # Yangi adminni bazaga qo'shamiz
            session.add(
                BotAdmin(
                    telegram_id=888,
                    added_by=ADMIN,
                )
            )
            await session.commit()

            # Qo'shilgan admin
            admin = fake_cb("manual:approve:1", uid=888)

            allowed = await admin_filter(
                admin,
                settings=settings,
                session=session,
            )

            assert allowed is True

    run_db(scenario)


def test_manual_payment_cannot_be_approved_twice(run_db):
    """Bitta to'lov ikki marta tasdiqlanmasligi kerak."""
    from app.database.models import Order, Payment, User
    from app.services.payments.manual import review_manual_payment

    async def scenario(sm, settings):
        async with sm() as session:
            user = User(
                telegram_id=123456,
                first_name="Test",
                language="uz",
            )
            session.add(user)
            await session.flush()

            order = Order(
                public_id="SS-TEST-001",
                user_id=user.id,
                kind="essay",
                subject="Test",
                topic="Test mavzu",
                params={"pages": 5},
                price=3000,
                is_free=False,
                status="awaiting_payment",
            )
            session.add(order)
            await session.flush()

            from app.database.models import PaymentCard

            card = PaymentCard(
                card_number="8600123412341234",
                is_active=True,
                opening_balance=0,
            )
            session.add(card)
            await session.flush()

            payment = Payment(
                order_id=order.id,
                provider="manual",
                external_id="MAN-TEST-001",
                pay_url="",
                amount=3000,
                card_id=card.id,
                status="under_review",
                receipt_file_id="test_receipt_file_id",
            )
            session.add(payment)
            await session.commit()

            first = await review_manual_payment(
                session=session,
                payment_id=payment.id,
                admin_telegram_id=777,
                approved=True,
                admin_authorized=True,
            )

            assert first.ok is True

            second = await review_manual_payment(
                session=session,
                payment_id=payment.id,
                admin_telegram_id=888,
                approved=True,
                admin_authorized=True,
            )

            assert second.ok is False

            await session.refresh(order)
            await session.refresh(payment)

            assert order.status == "queued"
            assert payment.status == "paid"

    run_db(scenario)


def test_rejected_receipt_can_be_resubmitted(run_db):
    """Rad etilgan chekni qayta yuborish mumkin."""
    from app.database.models import (
        User, Order, Payment, PaymentCard
    )
    from app.services.payments.manual import (
        submit_receipt,
        review_manual_payment,
    )

    async def scenario(sm, settings):
        async with sm() as session:
            user = User(
                telegram_id=123456,
                first_name="Test",
                language="uz",
            )
            session.add(user)
            await session.flush()

            order = Order(
                public_id="SS-TEST-002",
                user_id=user.id,
                kind="essay",
                subject="Test",
                topic="Test mavzu",
                params={"pages": 5},
                price=3000,
                is_free=False,
                status="awaiting_payment",
            )
            session.add(order)
            await session.flush()

            card = PaymentCard(
                card_number="8600123412341234",
                is_active=True,
                opening_balance=0,
            )
            session.add(card)
            await session.flush()

            payment = Payment(
                order_id=order.id,
                provider="manual",
                external_id="MAN-TEST-002",
                pay_url="",
                amount=3000,
                card_id=card.id,
                status="under_review",
                receipt_file_id="old_receipt",
            )
            session.add(payment)
            await session.commit()

            rejected = await review_manual_payment(
                session=session,
                payment_id=payment.id,
                admin_telegram_id=777,
                approved=False,
                admin_authorized=True,
                reason="To'lov tasdiqlanmadi",
            )

            assert rejected.ok is True

            await session.refresh(payment)
            assert payment.status == "rejected"

            resubmitted = await submit_receipt(
                session=session,
                payment_id=payment.id,
                user_id=user.id,
                file_id="new_receipt",
            )

            assert resubmitted.ok is True

            await session.refresh(payment)
            await session.refresh(order)

            assert payment.status == "under_review"
            assert payment.receipt_file_id == "new_receipt"
            assert order.status == "awaiting_payment"

    run_db(scenario)



def test_receipt_retry_limit(run_db):
    """Chekni 3 martadan ortiq qayta so'rash mumkin emas."""

    from app.database.models import User, Order, Payment, PaymentCard
    from app.services.payments.manual import (
        request_new_receipt,
        submit_receipt,
        review_manual_payment,
    )

    async def scenario(sm, settings):
        async with sm() as session:
            user = User(
                telegram_id=123456,
                first_name="Test",
                language="uz",
            )
            session.add(user)
            await session.flush()

            order = Order(
                public_id="SS-RETRY-001",
                user_id=user.id,
                kind="essay",
                subject="Test",
                topic="Test mavzu",
                params={"pages": 5},
                price=3000,
                is_free=False,
                status="awaiting_payment",
            )
            session.add(order)
            await session.flush()

            card = PaymentCard(
                card_number="8600123412341234",
                is_active=True,
                opening_balance=0,
            )
            session.add(card)
            await session.flush()

            payment = Payment(
                order_id=order.id,
                provider="manual",
                external_id="MAN-RETRY-TEST",
                pay_url="",
                amount=3000,
                card_id=card.id,
                status="under_review",
                receipt_file_id="original_receipt",
            )
            session.add(payment)
            await session.commit()

            # Uch marta chekni qayta so'raymiz.
            for attempt in range(1, 4):
                result = await request_new_receipt(
                    session=session,
                    payment_id=payment.id,
                    admin_telegram_id=777,
                    admin_authorized=True,
                )

                assert result.ok is True

                await session.refresh(payment)

                assert payment.receipt_retry_count == attempt
                assert payment.status == "receipt_needed"
                assert payment.receipt_file_id is None

                # Eski chekni tasdiqlab bo'lmaydi.
                approval = await review_manual_payment(
                    session=session,
                    payment_id=payment.id,
                    admin_telegram_id=888,
                    approved=True,
                    admin_authorized=True,
                )
                assert approval.ok is False

                # Foydalanuvchi yangi chek yuboradi.
                submitted = await submit_receipt(
                    session=session,
                    payment_id=payment.id,
                    user_id=user.id,
                    file_id=f"receipt_{attempt}",
                )

                assert submitted.ok is True

                await session.refresh(payment)
                assert payment.status == "under_review"

            # To'rtinchi marta so'rash taqiqlanadi.
            fourth = await request_new_receipt(
                session=session,
                payment_id=payment.id,
                admin_telegram_id=777,
                admin_authorized=True,
            )

            assert fourth.ok is False
            assert fourth.reason == "retry_limit_reached"

            await session.refresh(payment)
            await session.refresh(order)

            assert payment.receipt_retry_count == 3
            assert order.status == "awaiting_payment"

    run_db(scenario)


def test_final_rejected_receipt_cannot_be_resubmitted(run_db):
    """Yakuniy rad etilgan to'lovga yangi chek qabul qilinmaydi."""

    from app.database.models import User, Order, Payment, PaymentCard
    from app.services.payments.manual import submit_receipt

    async def scenario(sm, settings):
        async with sm() as session:
            user = User(
                telegram_id=123456,
                first_name="Test",
                language="uz",
            )
            session.add(user)
            await session.flush()

            order = Order(
                public_id="SS-FINAL-001",
                user_id=user.id,
                kind="essay",
                subject="Test",
                topic="Test mavzu",
                params={"pages": 5},
                price=3000,
                is_free=False,
                status="awaiting_payment",
            )
            session.add(order)
            await session.flush()

            card = PaymentCard(
                card_number="8600123412341234",
                is_active=True,
                opening_balance=0,
            )
            session.add(card)
            await session.flush()

            payment = Payment(
                order_id=order.id,
                provider="manual",
                external_id="MAN-FINAL-001",
                pay_url="",
                amount=3000,
                card_id=card.id,
                status="final_rejected",
                receipt_retry_count=3,
                receipt_file_id="last_receipt",
            )
            session.add(payment)
            await session.commit()

            result = await submit_receipt(
                session=session,
                payment_id=payment.id,
                user_id=user.id,
                file_id="another_receipt",
            )

            assert result.ok is False

            await session.refresh(payment)
            await session.refresh(order)

            assert payment.status == "final_rejected"
            assert payment.receipt_file_id == "last_receipt"
            assert order.status == "awaiting_payment"

    run_db(scenario)


def test_admin_can_final_reject_immediately(run_db):
    """Admin chekni qayta so'ramasdan yakuniy rad eta oladi."""

    from app.database.models import (
        User, Order, Payment, PaymentCard, CardTransaction
    )
    from app.services.payments.manual import (
        review_manual_payment,
        submit_receipt,
    )
    from sqlalchemy import select

    async def scenario(sm, settings):
        async with sm() as session:
            user = User(
                telegram_id=123456,
                first_name="Test",
                language="uz",
            )
            session.add(user)
            await session.flush()

            order = Order(
                public_id="SS-FINAL-002",
                user_id=user.id,
                kind="essay",
                subject="Test",
                topic="Test mavzu",
                params={"pages": 5},
                price=3000,
                is_free=False,
                status="awaiting_payment",
            )
            session.add(order)
            await session.flush()

            card = PaymentCard(
                card_number="8600123412341234",
                is_active=True,
                opening_balance=0,
            )
            session.add(card)
            await session.flush()

            payment = Payment(
                order_id=order.id,
                provider="manual",
                external_id="MAN-FINAL-002",
                pay_url="",
                amount=3000,
                card_id=card.id,
                status="under_review",
                receipt_file_id="first_receipt",
                receipt_retry_count=0,
            )
            session.add(payment)
            await session.commit()

            # Admin birinchi tekshiruvdayoq yakuniy rad etadi.
            result = await review_manual_payment(
                session=session,
                payment_id=payment.id,
                admin_telegram_id=777,
                approved=False,
                admin_authorized=True,
                final_rejection=True,
                reason="To'lov tasdiqlanmadi.",
            )

            assert result.ok is True

            await session.refresh(payment)
            await session.refresh(order)

            assert payment.status == "final_rejected"
            assert payment.receipt_retry_count == 0
            assert order.status == "awaiting_payment"

            # Foydalanuvchi yangi chek yubora olmaydi.
            resubmit = await submit_receipt(
                session=session,
                payment_id=payment.id,
                user_id=user.id,
                file_id="second_receipt",
            )

            assert resubmit.ok is False

            # Yakuniy rad etilgan chek tasdiqlanmaydi.
            approval = await review_manual_payment(
                session=session,
                payment_id=payment.id,
                admin_telegram_id=888,
                approved=True,
                admin_authorized=True,
            )

            assert approval.ok is False

            # Karta hisobiga tushum yozilmasligi kerak.
            transaction = await session.scalar(
                select(CardTransaction).where(
                    CardTransaction.payment_id == payment.id
                )
            )

            assert transaction is None

    run_db(scenario)
