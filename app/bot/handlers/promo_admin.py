from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy import select, update

from app.bot.filters.admin import IsOwner
from app.database.models import PromoCode, User


router = Router()
router.message.filter(IsOwner())
router.callback_query.filter(IsOwner())


class PromoAdminStates(StatesGroup):
    waiting_for_code = State()


@router.message(Command("promokod"))
async def promo_admin_menu(message: Message, session):
    active = await session.scalar(
        select(PromoCode)
        .where(PromoCode.is_active.is_(True))
        .order_by(PromoCode.id.desc())
    )

    builder = InlineKeyboardBuilder()
    builder.button(text="➕ Yangi promokod", callback_data="promo_admin:new")
    builder.button(text="🔴 Promokodni o‘chirish", callback_data="promo_admin:disable")
    builder.adjust(1)

    if active:
        status = f"Faol promokod: {active.code}"
    else:
        status = "Hozir faol promokod mavjud emas."

    await message.answer(
        f"🎟 Promokod boshqaruvi\n\n{status}",
        reply_markup=builder.as_markup(),
    )


@router.callback_query(F.data == "promo_admin:new")
async def promo_new_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(PromoAdminStates.waiting_for_code)
    await callback.message.answer(
        "Yangi promokod nomini yuboring.\n\n"
        "Bekor qilish uchun /cancel buyrug‘ini yuboring."
    )
    await callback.answer()


@router.message(PromoAdminStates.waiting_for_code, F.text)
async def promo_save(message: Message, state: FSMContext, session):
    code = message.text.strip()

    if not code or len(code) > 128:
        await message.answer("Promokod 1–128 belgidan iborat bo‘lishi kerak.")
        return

    active = await session.scalar(
        select(PromoCode)
        .where(PromoCode.is_active.is_(True))
        .order_by(PromoCode.id.desc())
    )

    if active and active.code == code:
        await message.answer("Bu promokod hozir ham faol.")
        await state.clear()
        return

    # Eski faol promokodlarni o‘chiramiz.
    old_ids = list(
        await session.scalars(
            select(PromoCode.id).where(PromoCode.is_active.is_(True))
        )
    )

    if old_ids:
        await session.execute(
            update(User)
            .where(User.premium_promo_id.in_(old_ids))
            .values(is_premium=False, premium_promo_id=None)
        )

        await session.execute(
            update(PromoCode)
            .where(PromoCode.id.in_(old_ids))
            .values(is_active=False)
        )

    new_promo = PromoCode(code=code, is_active=True)
    session.add(new_promo)
    await session.commit()
    await state.clear()

    await message.answer(
        f"✅ Yangi promokod faollashtirildi!\n\n"
        f"Promokod: {code}\n"
        f"Eski promokod endi ishlamaydi."
    )


@router.callback_query(F.data == "promo_admin:disable")
async def promo_disable(callback: CallbackQuery, session):
    active_ids = list(
        await session.scalars(
            select(PromoCode.id).where(PromoCode.is_active.is_(True))
        )
    )

    if not active_ids:
        await callback.answer("Faol promokod yo‘q.", show_alert=True)
        return

    await session.execute(
        update(User)
        .where(User.premium_promo_id.in_(active_ids))
        .values(is_premium=False, premium_promo_id=None)
    )

    await session.execute(
        update(PromoCode)
        .where(PromoCode.id.in_(active_ids))
        .values(is_active=False)
    )

    await session.commit()

    await callback.message.answer(
        "🔴 Faol promokod o‘chirildi.\n"
        "Ushbu kod orqali Premium olgan foydalanuvchilarning Premium huquqi bekor qilindi."
    )
    await callback.answer()


@router.message(Command("cancel"), PromoAdminStates.waiting_for_code)
async def promo_cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Promokod yaratish bekor qilindi.")


@router.callback_query(F.data == "adm:promos")
async def promo_admin_button(callback: CallbackQuery, session):
    active = await session.scalar(
        select(PromoCode)
        .where(PromoCode.is_active.is_(True))
        .order_by(PromoCode.id.desc())
    )

    builder = InlineKeyboardBuilder()
    builder.button(
        text="➕ Yangi promokod",
        callback_data="promo_admin:new"
    )
    builder.button(
        text="🔴 Promokodni o'chirish",
        callback_data="promo_admin:disable"
    )
    builder.adjust(1)

    if active:
        status = f"Faol promokod: {active.code}"
    else:
        status = "Hozir faol promokod mavjud emas."

    await callback.message.answer(
        f"🎟 Promokod boshqaruvi\n\n{status}",
        reply_markup=builder.as_markup()
    )
    await callback.answer()
