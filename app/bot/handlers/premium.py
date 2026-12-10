import hmac

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from sqlalchemy import select

from app.database.models import PromoCode
from app.database.repositories import orders as repo
from app.localization.texts import t, texts

router = Router()


class PromoStates(StatesGroup):
    waiting_for_code = State()


def promo_keyboard(lang: str):
    button_text = (
        "🎟 Promokod kiritish"
        if lang == "uz"
        else "🎟 Ввести промокод"
    )

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=button_text,
                    callback_data="promo:enter",
                )
            ]
        ]
    )


@router.callback_query(F.data == "promo:enter")
async def enter_promo(callback: CallbackQuery, state: FSMContext, user):
    await state.set_state(PromoStates.waiting_for_code)

    text = (
        "Promokodingizni kiriting:"
        if user.language == "uz"
        else "Введите ваш промокод:"
    )

    cancel_text = (
        "Bekor qilish"
        if user.language == "uz"
        else "Отмена"
    )

    await callback.message.answer(
        text,
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text=cancel_text,
                        callback_data="promo:cancel",
                    )
                ]
            ]
        ),
    )

    await callback.answer()


@router.callback_query(F.data == "promo:cancel")
async def cancel_promo(callback: CallbackQuery, state: FSMContext, user):
    await state.clear()

    text = (
        "Promokod kiritish bekor qilindi."
        if user.language == "uz"
        else "Ввод промокода отменён."
    )

    await callback.message.answer(text)
    await callback.answer()


@router.message(PromoStates.waiting_for_code, F.text)
async def redeem_promo(message: Message, state: FSMContext, session, user):
    entered_code = message.text.strip()

    # Bazadan eng oxirgi faol promokodni olish
    active_promo = await session.scalar(
        select(PromoCode)
        .where(PromoCode.is_active.is_(True))
        .order_by(PromoCode.id.desc())
    )

    if (
        not active_promo
        or not hmac.compare_digest(entered_code, active_promo.code)
    ):
        text = (
            "❌ Promokod noto‘g‘ri yoki faol emas. Qayta kiriting:"
            if user.language == "uz"
            else "❌ Промокод неверный или неактивен. Попробуйте ещё раз:"
        )

        await message.answer(text)
        return

    if user.is_premium:
        await state.clear()

        await message.answer(
            "Sizda Premium huquqi allaqachon faol."
            if user.language == "uz"
            else "У вас уже активирован Premium."
        )
        return

    # Premium huquqini va uning manbasini saqlash
    user.is_premium = True
    user.premium_promo_id = active_promo.id

    session.add(user)
    await session.commit()

    await state.clear()

    await message.answer(
        "🎉 Premium muvaffaqiyatli faollashtirildi!\n\n"
        "Referat va taqdimotlarni cheksiz yaratishingiz mumkin."
        if user.language == "uz"
        else "🎉 Premium успешно активирован!\n\n"
        "Теперь вы можете создавать рефераты и презентации без ограничений."
    )


@router.message(F.text.in_(texts("btn_premium")))
async def premium(message: Message, state: FSMContext, session, settings, user):
    await state.clear()

    if user.is_premium:
        text = (
            "💎 Premium holati: FAOL\n\n"
            "Referat va taqdimotlar: cheksiz\n"
            "To‘lov: talab qilinmaydi."
            if user.language == "uz"
            else "💎 Premium: АКТИВЕН\n\n"
            "Рефераты и презентации: без ограничений\n"
            "Оплата: не требуется."
        )
    else:
        left = await repo.free_left(session, user.id, settings.free_limit)

        text = t(
            user.language,
            "premium",
            p_essay=settings.price_essay,
            p_slides=settings.price_slides,
            limit=settings.free_limit,
            left=left,
        )

    await message.answer(
        text,
        reply_markup=promo_keyboard(user.language),
    )