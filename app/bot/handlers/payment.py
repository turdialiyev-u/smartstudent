from aiogram import F, Router
from aiogram.types import CallbackQuery
from app.bot.handlers.flow import deliver
from app.database.repositories import orders as repo
from app.localization.texts import t
from app.services.notifier import Notifier
from aiogram.types import CopyTextButton, InlineKeyboardButton, InlineKeyboardMarkup
from app.database.models import PaymentCard
from app.services.payments.manual import start_manual_payment
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message
from app.services.payments.manual import submit_receipt
from app.bot.filters.admin import IsAdmin
from app.database.models import User
from app.services.payments.manual import review_manual_payment
from app.services.payments.manual import request_new_receipt

router = Router()

class ReceiptStates(StatesGroup):
    waiting_receipt = State()

@router.callback_query(F.data.startswith("paytest:"))
async def pay_test(cb: CallbackQuery, session, bot, settings, ai, payments, user):
    """TEST: provider callbackini taqlid qiladi. Tasdiq baribir server tomonida (imzo, summa, order ID) tekshiriladi."""
    await cb.answer()
    l, notifier = user.language, Notifier(bot, settings)
    order = await repo.get_by_public(session, cb.data.split(":", 1)[1], user.id)
    pay = await repo.payment_of(session, order.id) if order else None
    if not (order and pay and payments.can_simulate):
        return await cb.message.answer(t(l, "order_not_found"))
    res = await payments.process_callback(session, payments.simulate_callback(pay, order))
    if res.ok:
        await notifier.payment(user, order, "to'langan ✅")
        await cb.message.answer(t(l, "pay_ok"))
        await deliver(bot, settings, ai, session, user, order)
    elif res.reason == "already_paid":
        await cb.message.answer(t(l, "pay_already"))
    else:
        await notifier.payment(user, order, f"rad etildi ({res.reason})")
        await cb.message.answer(t(l, "pay_rejected", reason=res.reason))


@router.callback_query(F.data.startswith("manual:card:"))
async def manual_card_select(
    cb: CallbackQuery,
    session,
    user,
):
    """Foydalanuvchi to'lov kartasini tanlaydi."""
    await cb.answer()

    try:
        _, _, public_id, raw_card_id = cb.data.split(":")
        card_id = int(raw_card_id)
    except (ValueError, AttributeError):
        await cb.message.answer("Karta tanlashda xatolik.")
        return

    order = await repo.get_by_public(
        session, public_id, user.id
    )

    if order is None:
        await cb.message.answer("Buyurtma topilmadi.")
        return

    card = await session.get(PaymentCard, card_id)

    if card is None or not card.is_active:
        await cb.message.answer(
            "Bu karta hozir faol emas. Boshqa kartani tanlang."
        )
        return

    from app.core.config import get_settings
    from sqlalchemy.engine import make_url
    settings = get_settings()
    if settings.test_mode:
        if make_url(settings.database_url).database != "smartstudent_test":
            raise RuntimeError("XAVF: TEST_MODE noto'g'ri bazada")
        if card.card_number != "0000000000000000":
            await cb.message.answer("TEST: faqat soxta karta ruxsat etiladi.")
            return

    try:
        pay = await start_manual_payment(
            session, order, card.id
        )
    except ValueError as exc:
        await cb.message.answer(str(exc))
        return


    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📋 Karta raqamini nusxalash",
                    copy_text=CopyTextButton(
                        text=card.card_number
                    ),
                )
            ],
            [
                InlineKeyboardButton(
                    text="🧾 To'lov chekini yuborish",
                    callback_data=(
                        f"manual:receipt:{order.public_id}"
                    ),
                )
            ],
        ]
    )


    await cb.message.answer(
        ("🧪 TEST: PUL YUBORMANG. Faqat sinov chekini yuboring.\n\n" if settings.test_mode else "")
        + f"💳 Karta raqami:\n"
        + f"`{card.card_number}`\n\n"
        f"💰 To'lov: {pay.amount:,} so'm\n"
        f"📦 Buyurtma: {order.public_id}\n\n"
        "To'lovni amalga oshirgach, "
        "chek yoki skrinshot yuboring.\n\n"
        "⚠️ Chek admin tomonidan tekshirilmaguncha "
        "buyurtma generatsiya qilinmaydi.",
        parse_mode="Markdown",
        reply_markup=keyboard,
    )


@router.callback_query(F.data.startswith("manual:receipt:"))
async def manual_receipt_start(
    cb: CallbackQuery,
    session,
    user,
    state: FSMContext,
):
    """Foydalanuvchidan to'lov chekini so'raydi."""
    await cb.answer()

    public_id = cb.data.split(":", 2)[2]

    order = await repo.get_by_public(
        session, public_id, user.id
    )

    if order is None or order.status != "awaiting_payment":
        await cb.message.answer(
            "Buyurtma topilmadi yoki to'lov holati mos emas."
        )
        return

    pay = await repo.payment_of(session, order.id)

    if (
        pay is None
        or pay.provider != "manual"
        or pay.card_id is None
            or pay.status not in (
            "pending",
            "rejected",
            "receipt_needed",
    )
    ):
        await cb.message.answer(
            "Bu buyurtma uchun chek yuborish mumkin emas."
        )
        return

    await state.set_state(ReceiptStates.waiting_receipt)
    await state.update_data(payment_id=pay.id)

    await cb.message.answer(
        f"🧾 Buyurtma: {order.public_id}\n\n"
        "To'lov chekini rasm yoki PDF fayl sifatida yuboring.\n"
        "Chek admin tomonidan tekshiriladi."
    )


@router.message(ReceiptStates.waiting_receipt)
async def manual_receipt_save(
    message: Message,
    session,
    user,
    state: FSMContext,
    bot,
    settings,
):
    """Chekni tegishli to'lovga bog'laydi."""

    file_id = None

    if message.photo:
        file_id = message.photo[-1].file_id
    elif (
        message.document
        and message.document.mime_type
        in ("application/pdf", "image/jpeg", "image/png")
    ):
        file_id = message.document.file_id

    if file_id is None:
        await message.answer(
            "Iltimos, chekni rasm yoki PDF shaklida yuboring."
        )
        return

    data = await state.get_data()
    payment_id = data.get("payment_id")

    if not isinstance(payment_id, int):
        await state.clear()
        await message.answer(
            "To'lov ma'lumoti topilmadi. Qaytadan urinib ko'ring."
        )
        return

    result = await submit_receipt(
        session=session,
        payment_id=payment_id,
        user_id=user.id,
        file_id=file_id,
    )

    if not result.ok:
        await state.clear()
        await message.answer(
            f"Chekni qabul qilib bo'lmadi: {result.reason}"
        )
        return

    await state.clear()

    await message.answer(
        "✅ To'lov chekingiz qabul qilindi.\n\n"
        "⏳ To'lov admin tomonidan tekshirilmoqda.\n"
        "Tasdiqlangandan keyin buyurtmangiz "
        "generatsiya qilinadi."
    )

    notifier = Notifier(bot, settings)

    keyboard = manual_review_keyboard(payment_id)

    sent = await notifier.payment_receipt(
        user=user,
        order=result.order,
        payment_id=payment_id,
        message=message,
        session=session,
        reply_markup=keyboard,
    )

    if not sent:
        await message.answer(
            "⚠️ Chekingiz saqlandi, ammo administratorga "
            "xabarnoma yetkazilmadi.\n"
            "To'lov tekshiruvda qoladi. "
            "Administrator bilan bog'lanishingiz mumkin."
        )




def manual_review_keyboard(payment_id: int) -> InlineKeyboardMarkup:
    """Owner va adminlar uchun to'lovni tekshirish tugmalari."""

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ To'lovni tasdiqlash",
                    callback_data=f"manual:approve:{payment_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="🔄 Chekni qayta so'rash",
                    callback_data=f"manual:retry:{payment_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="❌ To'lovni rad etish",
                    callback_data=f"manual:reject:{payment_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="⛔ Yakuniy rad etish",
                    callback_data=f"manual:final_reject:{payment_id}",
                )
            ],
        ]
    )




@router.callback_query(
    F.data.startswith("manual:approve:"),
    IsAdmin(),
)
async def manual_approve(
    cb: CallbackQuery,
    session,
    bot,
    settings,
    ai,
):
    """Owner yoki admin to'lovni tasdiqlaydi."""

    await cb.answer()

    try:
        payment_id = int(cb.data.split(":")[-1])
    except (ValueError, AttributeError):
        await cb.message.answer("To'lov ID noto'g'ri.")
        return

    result = await review_manual_payment(
        session=session,
        payment_id=payment_id,
        admin_telegram_id=cb.from_user.id,
        approved=True,
        admin_authorized=True,
    )

    if not result.ok:
        await cb.message.answer(
            f"To'lovni tasdiqlab bo'lmadi: {result.reason}"
        )
        return

    order = result.order

    if settings.test_mode:
        from sqlalchemy.engine import make_url
        if make_url(settings.database_url).database != "smartstudent_test":
            raise RuntimeError("XAVF: TEST_MODE noto'g'ri bazada")
        await cb.message.answer(
            "TEST REJIMI\n"
            "To'lov sinov tariqasida tasdiqlandi.\n"
            f"Buyurtma: {order.public_id}\n"
            "Haqiqiy pul qabul qilinmadi.\n"
            "AI generatsiyasi ishga tushirilmadi."
        )
        return
    customer = await session.get(User, order.user_id)

    await cb.message.answer(
        f"✅ To'lov tasdiqlandi.\n"
        f"📦 Buyurtma: {order.public_id}\n"
        f"💰 Summa: {order.price:,} so'm\n\n"
        "AI generatsiyasi boshlanmoqda."
    )

    if customer is None:
        await cb.message.answer(
            "⚠️ Foydalanuvchi topilmadi. "
            "Buyurtma generatsiya navbatida qoldi."
        )
        return

    await bot.send_message(
        customer.telegram_id,
        f"✅ To'lovingiz tasdiqlandi!\n\n"
        f"📦 Buyurtma: {order.public_id}\n"
        "⏳ Hujjatingiz tayyorlanmoqda."
    )

    await deliver(
        bot,
        settings,
        ai,
        session,
        customer,
        order,
    )


@router.callback_query(
    F.data.startswith("manual:reject:"),
    IsAdmin(),
)
async def manual_reject(
    cb: CallbackQuery,
    session,
    bot,
):
    """Owner yoki admin to'lov chekini rad etadi."""

    await cb.answer()

    try:
        payment_id = int(cb.data.split(":")[-1])
    except (ValueError, AttributeError):
        await cb.message.answer("To'lov ID noto'g'ri.")
        return

    result = await review_manual_payment(
        session=session,
        payment_id=payment_id,
        admin_telegram_id=cb.from_user.id,
        approved=False,
        admin_authorized=True,
        reason="To'lov bank hisobida tasdiqlanmadi.",
    )

    if not result.ok:
        await cb.message.answer(
            f"To'lovni rad etib bo'lmadi: {result.reason}"
        )
        return

    order = result.order
    customer = await session.get(User, order.user_id)

    await cb.message.answer(
        f"❌ To'lov rad etildi.\n"
        f"📦 Buyurtma: {order.public_id}"
    )

    if customer is not None:
        await bot.send_message(
            customer.telegram_id,
            f"❌ To'lov chekingiz tasdiqlanmadi.\n\n"
            f"📦 Buyurtma: {order.public_id}\n\n"
            "Iltimos, to'lov ma'lumotlarini tekshiring "
            "va chekni qayta yuboring."
        )


@router.callback_query(
    F.data.startswith("manual:retry:"),
    IsAdmin(),
)
async def manual_retry_receipt(
    cb: CallbackQuery,
    session,
    bot,
):
    """Owner yoki admin yangi chek so'raydi."""

    await cb.answer()

    try:
        payment_id = int(cb.data.split(":")[-1])
    except (ValueError, AttributeError):
        await cb.message.answer("To'lov ID noto'g'ri.")
        return

    result = await request_new_receipt(
        session=session,
        payment_id=payment_id,
        admin_telegram_id=cb.from_user.id,
        admin_authorized=True,
    )

    if not result.ok:
        await cb.message.answer(
            f"Chekni qayta so'rab bo'lmadi: {result.reason}"
        )
        return

    order = result.order
    customer = await session.get(User, order.user_id)

    await cb.message.answer(
        f"🔄 Yangi chek so'raldi.\n"
        f"📦 Buyurtma: {order.public_id}"
    )

    if customer is None:
        await cb.message.answer(
            "⚠️ Foydalanuvchi topilmadi."
        )
        return

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🧾 Chekni qayta yuborish",
                    callback_data=(
                        f"manual:receipt:{order.public_id}"
                    ),
                )
            ]
        ]
    )

    await bot.send_message(
        customer.telegram_id,
        "🔄 To'lov chekingizni qayta yuborishingizni "
        "so'raymiz.\n\n"
        f"📦 Buyurtma: {order.public_id}\n\n"
        "Yuborgan chekingiz orqali to'lovni "
        "tasdiqlash imkoni bo'lmadi.\n\n"
        "Iltimos, bank ilovasidan asl elektron chekni "
        "yuklab, rasm yoki PDF shaklida yuboring.\n\n"
        "⚠️ Qayta to'lov qilish shart emas.\n"
        "To'lov bank hisobida tasdiqlangandan keyin "
        "buyurtmangiz tayyorlanadi.",
        reply_markup=keyboard,
    )


@router.callback_query(
    F.data.startswith("manual:final_reject:"),
    IsAdmin(),
)
async def manual_final_reject(
    cb: CallbackQuery,
    session,
    bot,
):
    """Owner yoki admin to'lovni yakuniy rad etadi."""

    await cb.answer()

    try:
        payment_id = int(cb.data.split(":")[-1])
    except (ValueError, AttributeError):
        await cb.message.answer("To'lov ID noto'g'ri.")
        return

    result = await review_manual_payment(
        session=session,
        payment_id=payment_id,
        admin_telegram_id=cb.from_user.id,
        approved=False,
        admin_authorized=True,
        final_rejection=True,
        reason="To'lov tasdiqlanmadi. Yakuniy rad etildi.",
    )

    if not result.ok:
        await cb.message.answer(
            f"Yakuniy rad etib bo'lmadi: {result.reason}"
        )
        return

    order = result.order
    customer = await session.get(User, order.user_id)

    await cb.message.answer(
        f"⛔ To'lov yakuniy rad etildi.\n"
        f"📦 Buyurtma: {order.public_id}"
    )

    if customer is not None:
        await bot.send_message(
            customer.telegram_id,
            "⛔ To'lovingiz tasdiqlanmadi.\n\n"
            f"📦 Buyurtma: {order.public_id}\n\n"
            "Ushbu buyurtma bo'yicha yangi chek "
            "qabul qilinmaydi.\n\n"
            "Agar to'lovni amalga oshirgan bo'lsangiz, "
            "xavotir olmang.\n\n"
            "📞 Administrator bilan bog'lanish:\n"
            "1. Botning bosh menyusiga o'ting.\n"
            "2. «Yordam» bo'limini tanlang.\n"
            "3. To'lov muammosi haqida xabar yozing.\n"
            "4. Buyurtma raqami va bankdagi tranzaksiya "
            "ma'lumotlarini yuboring.\n\n"
            "👨‍💻 Administrator murojaatingizni "
            "ko'rib chiqadi."

        )

