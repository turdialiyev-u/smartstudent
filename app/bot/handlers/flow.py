"""Buyurtma berish va fayllarni yetkazish uchun umumiy jarayon."""
from __future__ import annotations
from pathlib import Path
from aiogram.types import FSInputFile
from app.bot.keyboards.common import main_menu, pay_kb
from app.database.repositories import orders as repo
from app.localization.texts import t
from app.services.notifier import Notifier
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy import select
from app.database.models import PaymentCard
from app.services.orders import (
    GenerationError,
    check_generation_available,
    create_order,
    run_generation,
)


async def show_manual_cards(bot, session, user, order) -> bool:
    """Pullik buyurtma uchun faol kartalarni ko'rsatadi."""

    cards = (
        await session.scalars(
            select(PaymentCard)
            .where(PaymentCard.is_active.is_(True))
            .order_by(PaymentCard.id)
        )
    ).all()

    from app.core.config import get_settings
    from sqlalchemy.engine import make_url
    settings = get_settings()
    if settings.test_mode:
        if make_url(settings.database_url).database != "smartstudent_test":
            raise RuntimeError("XAVF: TEST_MODE noto'g'ri bazada")
        cards = [c for c in cards if c.card_number == "0000000000000000"]

    if not cards:
        await bot.send_message(
            user.telegram_id,
            "Hozircha to'lov qabul qilish uchun "
            "faol bank kartasi mavjud emas.\n"
            "Iltimos, keyinroq urinib ko'ring.",
            reply_markup=main_menu(user.language),
        )
        return False

    buttons = []

    for card in cards:
        buttons.append([
            InlineKeyboardButton(
                text=f"💳 Karta •••• {card.card_number[-4:]}",
                callback_data=(
                    f"manual:card:{order.public_id}:{card.id}"
                ),
            )
        ])

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=buttons
    )

    await bot.send_message(
        user.telegram_id,
        ("🧪 TEST REJIMI — HAQIQIY PUL YUBORMANG!\n\n" if get_settings().test_mode else "")
        + f"💳 Buyurtma: {order.public_id}\n"
        + f"💰 To'lov summasi: {order.price:,} so'm\n\n"
        "To'lov qilish uchun quyidagi "
        "kartalardan birini tanlang:",
        reply_markup=keyboard,
    )

    return True




async def show_payment(bot, session, payments, user, order) -> None:
    """Pullik buyurtma uchun to'lov usulini ko'rsatadi."""

    # Mavjud to'lovni tekshiramiz.
    existing = await repo.payment_of(session, order.id)

    # Qo'lda to'lov mavjud bo'lsa, uning holatini tekshiramiz.
    if existing is not None and existing.provider == "manual":

        # Yakuniy rad etilgan buyurtma qayta ochilmaydi.
        if existing.status == "final_rejected":
            await bot.send_message(
                user.telegram_id,
                "⛔ Ushbu buyurtma bo'yicha to'lov "
                "yakuniy rad etilgan.\n\n"
                "Yangi chek yuborish mumkin emas.\n"
                "Agar to'lovni amalga oshirgan bo'lsangiz, "
                "bosh menyudagi «Yordam» bo'limi orqali "
                "administratorga murojaat qiling.",
                reply_markup=main_menu(user.language),
            )
            return

        # Chek administrator tekshiruvida.
        if existing.status == "under_review":
            await bot.send_message(
                user.telegram_id,
                "🧾 Chekingiz administratorlar tomonidan "
                "tekshirilmoqda.",
            )
            return

        # To'lov allaqachon tasdiqlangan.
        if existing.status == "paid":
            await bot.send_message(
                user.telegram_id,
                "✅ Ushbu buyurtma uchun to'lov "
                "allaqachon tasdiqlangan.",
            )
            return

        # Boshqa ruxsat etilgan holatlarda kartalarni ko'rsatamiz.
        await show_manual_cards(bot, session, user, order)
        return

    # Faol bank kartalarini tekshiramiz.
    active_card = await session.scalar(
        select(PaymentCard.id)
        .where(PaymentCard.is_active.is_(True))
        .limit(1)
    )

    # Yangi qo'lda to'lov uchun kartalarni ko'rsatamiz.
    if existing is None and active_card is not None:
        await show_manual_cards(bot, session, user, order)
        return

    # Eski to'lov provayderi mavjud bo'lsa,
    # uning avvalgi ishlash tartibini saqlaymiz.
    if payments.available:
        l = user.language

        pay = existing or await payments.start(session, order)

        text = t(
            l,
            "pay_required",
            oid=order.public_id,
            service=t(l, f"service_{order.kind}"),
            amount=order.price,
            url=pay.pay_url,
        )

        if payments.can_simulate:
            text += t(l, "pay_test_note")

        await bot.send_message(
            user.telegram_id,
            text,
            reply_markup=pay_kb(
                l,
                order.public_id,
                payments.can_simulate,
            ),
        )
        return

    # Hech qanday to'lov provayderi mavjud bo'lmasa.
    await show_manual_cards(bot, session, user, order)




async def deliver(bot, settings, ai, session, user, order) -> bool:
    """Fayllarni yaratadi va foydalanuvchi hamda adminga yuboradi."""
    l = user.language
    notifier = Notifier(bot, settings)

    await bot.send_message(
        user.telegram_id,
        t(l, "generating"),
    )

    try:
        res = await run_generation(
            session,
            settings,
            ai,
            order,
            user,
        )

    except GenerationError as e:
        await bot.send_message(
            user.telegram_id,
            t(
                l,
                "failed" if order.is_free else "failed_paid",
            ),
            reply_markup=main_menu(l),
        )

        await notifier.generation(
            user,
            order,
            False,
            str(e),
        )

        return False

    # 1. Tayyor fayllarni foydalanuvchiga yuborish
    for fmt, path in res.files:
        await bot.send_document(
            user.telegram_id,
            FSInputFile(path),
            caption=f"{order.public_id} · {fmt.upper()}",
        )

    # 2. Bepul limitni hisoblash
    left = await repo.free_left(
        session,
        user.id,
        settings.free_limit,
    )

    text = t(
        l,
        "done",
        oid=order.public_id,
        left=left,
        limit=settings.free_limit,
    )

    if res.is_demo:
        text += t(l, "demo_note")

    await bot.send_message(
        user.telegram_id,
        text,
        reply_markup=main_menu(l),
    )

    # 3. Administratorga generatsiya natijasini yuborish
    await notifier.generation(
        user,
        order,
        True,
    )

    # 4. Administratorga tayyor fayllarni yuborish
    await notifier.generated_files(
        user,
        order,
        res.files,
    )

    return True




async def submit_order(
    bot, settings, ai, session, payments,
    user, kind: str, params: dict
):
    l = user.language
    notifier = Notifier(bot, settings)
    has_active_card = await session.scalar(
        select(PaymentCard.id)
        .where(PaymentCard.is_active.is_(True))
        .limit(1)
    ) is not None
    # Pullik buyurtma uchun to'lov tizimini tekshirish
    if (
        not settings.free_mode
        and not user.is_premium
        and await repo.free_left(
            session, user.id, settings.free_limit
        ) <= 0
            and not payments.available
            and not has_active_card
    ):
        await bot.send_message(
            user.telegram_id,
            t(l, "pay_unavailable"),
            reply_markup=main_menu(l),
        )
        return None

    # Buyurtmani yaratish
    order = await create_order(
        session, settings, user, kind, params
    )

    # Faqat alohida TEST bazada: mock AI bo'lsa ham to'lov UI ni sinash.
    from sqlalchemy.engine import make_url
    test_payments = bool(
        settings.test_mode
        and make_url(settings.database_url).database == "smartstudent_test"
    )
    if settings.test_mode and not test_payments:
        raise RuntimeError("XAVF: TEST_MODE faqat smartstudent_test bazasida mumkin")

    # Pullik buyurtmada dastlabki AI tekshiruvi
    if not order.is_free and not test_payments:
        check = await check_generation_available(
            settings, ai, kind, params
        )

        if not check.available:
            order.status = "failed"
            order.error = check.reason
            session.add(order)
            await session.commit()

            await bot.send_message(
                user.telegram_id,
                "Hozircha buyurtmani bajarish imkoniyati "
                "mavjud emas.\n"
                f"Sabab: {check.reason}\n\n"
                "Sizdan to'lov talab qilinmaydi.",
                reply_markup=main_menu(l),
            )
            return order

    await notifier.new_order(user, order)

    if order.is_free:
        await bot.send_message(
            user.telegram_id,
            t(l, "free_order", oid=order.public_id),
        )
        await deliver(
            bot, settings, ai, session, user, order
        )
    else:
        await show_payment(
            bot, session, payments, user, order
        )

    return order



async def send_order_files(bot, session, user, order) -> bool:
    sent = 0
    for f in await repo.files_of(session, order.id):
        if Path(f.path).exists():
            await bot.send_document(user.telegram_id, FSInputFile(f.path), caption=f"{order.public_id} · {f.fmt.upper()}")
            sent += 1
    if not sent:
        await bot.send_message(user.telegram_id, t(user.language, "files_missing"))
    return bool(sent)
