
from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton as IB,
    InlineKeyboardMarkup as IM,
    Message,
)
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.bot.filters.admin import IsOwner
from app.database.models import BotAdmin

log = logging.getLogger(__name__)

router = Router()
router.message.filter(IsOwner())
router.callback_query.filter(IsOwner())


class AdminManageStates(StatesGroup):
    add_admin = State()


ADMIN_WELCOME = (
    "🎉 Tabriklaymiz!\n\n"
    "Siz SmartStudent botiga administrator etib tayinlandingiz.\n\n"
    "📋 Sizning imkoniyatlaringiz:\n\n"
    "📊 Bot statistikasini ko'rish\n"
    "👥 Foydalanuvchilar ro'yxatini ko'rish\n"
    "🔎 Telegram ID orqali qidirish\n"
    "🆘 Murojaatlarga javob berish\n"
    "✉️ Foydalanuvchilarga xabar va media yuborish\n"
    "📢 Barcha foydalanuvchilarga e'lon yuborish\n"
    "🐞 Xatoliklar jurnalini ko'rish\n\n"
    "🔐 Admin qo'shish, o'chirish va promokodlarni "
    "boshqarish faqat Owner uchun ruxsat etilgan.\n\n"
    "🛠 Admin panelini ochish: /admin"
)

ADMIN_REMOVED = (
    "ℹ️ SmartStudent botidagi administratorlik "
    "huquqingiz bekor qilindi.\n\n"
    "Botdan oddiy foydalanuvchi sifatida "
    "foydalanishda davom etishingiz mumkin."
)


def management_kb() -> IM:
    return IM(
        inline_keyboard=[
            [
                IB(
                    text="👥 Adminlar ro'yxati",
                    callback_data="owner:admins",
                )
            ],
            [
                IB(
                    text="➕ Admin qo'shish",
                    callback_data="owner:add",
                )
            ],
        ]
    )


def admin_actions_kb(telegram_id: int) -> IM:
    return IM(
        inline_keyboard=[
            [
                IB(
                    text="🗑 Adminni o'chirish",
                    callback_data=f"owner:remove:{telegram_id}",
                )
            ]
        ]
    )


async def show_admins(message: Message, session, settings):
    result = await session.scalars(
        select(BotAdmin).order_by(BotAdmin.id)
    )
    admins = result.all()

    await message.answer(
        f"👑 Owner: {settings.admin_id}\n"
        f"👥 Qo'shimcha adminlar: {len(admins)}"
    )

    if not admins:
        await message.answer(
            "Hozircha qo'shimcha adminlar mavjud emas.",
            reply_markup=management_kb(),
        )
        return

    for admin in admins:
        await message.answer(
            f"👤 Admin ID: {admin.telegram_id}\n"
            f"➕ Qo'shgan: {admin.added_by}\n"
            f"📅 Qo'shilgan: {admin.created_at:%d.%m.%Y %H:%M}",
            reply_markup=admin_actions_kb(admin.telegram_id),
        )


@router.message(Command("admins"))
async def admins_panel(
    message: Message,
    state: FSMContext,
):
    await state.clear()

    await message.answer(
        "👑 SmartStudent — adminlarni boshqarish",
        reply_markup=management_kb(),
    )


@router.callback_query(F.data == "owner:admins")
async def admins_list(
    cb: CallbackQuery,
    session,
    settings,
):
    await cb.answer()
    await show_admins(cb.message, session, settings)


@router.callback_query(F.data == "owner:add")
async def add_admin_start(
    cb: CallbackQuery,
    state: FSMContext,
):
    await cb.answer()

    await state.set_state(AdminManageStates.add_admin)

    await cb.message.answer(
        "➕ Yangi adminning Telegram ID raqamini yuboring.\n\n"
        "Bekor qilish: /admins"
    )


@router.message(
    AdminManageStates.add_admin,
    F.text,
    ~F.text.startswith("/"),
)
async def add_admin_finish(
    message: Message,
    state: FSMContext,
    session,
    settings,
    bot,
):
    value = message.text.strip()

    if not value.isascii() or not value.isdecimal():
        await message.answer(
            "❌ Telegram ID faqat raqamlardan iborat bo'lishi kerak."
        )
        return

    telegram_id = int(value)

    if telegram_id <= 0 or telegram_id > 9223372036854775807:
        await message.answer("❌ Telegram ID noto'g'ri.")
        return

    if telegram_id == settings.admin_id:
        await message.answer(
            "👑 Bu foydalanuvchi allaqachon Owner."
        )
        return

    existing = await session.scalar(
        select(BotAdmin).where(
            BotAdmin.telegram_id == telegram_id
        )
    )

    if existing is not None:
        await state.clear()
        await message.answer(
            "⚠️ Bu foydalanuvchi allaqachon admin.",
            reply_markup=management_kb(),
        )
        return

    admin = BotAdmin(
        telegram_id=telegram_id,
        added_by=message.from_user.id,
    )

    session.add(admin)

    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        await message.answer(
            "⚠️ Bu Telegram ID allaqachon adminlar "
            "ro'yxatida mavjud bo'lishi mumkin."
        )
        return
    except SQLAlchemyError:
        await session.rollback()
        log.exception("Adminni bazaga saqlashda xatolik")
        await message.answer(
            "❌ Adminni saqlashda xatolik yuz berdi."
        )
        return

    await state.clear()

    try:
        await bot.send_message(
            telegram_id,
            ADMIN_WELCOME,
        )
        notification = "✅ Yangi adminga xabar yuborildi."
    except TelegramAPIError as exc:
        log.warning(
            "Admin %s ga xabar yuborilmadi: %s",
            telegram_id,
            exc,
        )
        notification = (
            "⚠️ Admin bazaga qo'shildi, ammo xabar "
            "yetkazilmadi. Foydalanuvchi botni "
            "/start orqali ishga tushirganini tekshiring."
        )

    await message.answer(
        f"✅ Admin qo'shildi!\n"
        f"👤 Telegram ID: {telegram_id}\n\n"
        f"{notification}",
        reply_markup=management_kb(),
    )


@router.callback_query(F.data.startswith("owner:remove:"))
async def remove_admin_confirm(
    cb: CallbackQuery,
    session,
):
    await cb.answer()

    value = cb.data.removeprefix("owner:remove:")

    if not value.isascii() or not value.isdecimal():
        return

    telegram_id = int(value)

    admin = await session.scalar(
        select(BotAdmin).where(
            BotAdmin.telegram_id == telegram_id
        )
    )

    if admin is None:
        await cb.message.answer(
            "⚠️ Admin topilmadi. Ro'yxatni yangilang."
        )
        return

    await cb.message.answer(
        f"⚠️ {telegram_id} raqamli adminni "
        "ro'yxatdan o'chirishni tasdiqlaysizmi?",
        reply_markup=IM(
            inline_keyboard=[
                [
                    IB(
                        text="✅ Ha, o'chirish",
                        callback_data=f"owner:delete:{telegram_id}",
                    ),
                    IB(
                        text="❌ Bekor",
                        callback_data="owner:cancel",
                    ),
                ]
            ]
        ),
    )


@router.callback_query(F.data.startswith("owner:delete:"))
async def remove_admin_finish(
    cb: CallbackQuery,
    session,
    settings,
    bot,
):
    await cb.answer()

    value = cb.data.removeprefix("owner:delete:")

    if not value.isascii() or not value.isdecimal():
        return

    telegram_id = int(value)

    if telegram_id == settings.admin_id:
        await cb.message.answer(
            "❌ Ownerni adminlar ro'yxatidan o'chirib bo'lmaydi."
        )
        return

    admin = await session.scalar(
        select(BotAdmin).where(
            BotAdmin.telegram_id == telegram_id
        )
    )

    if admin is None:
        await cb.message.answer(
            "⚠️ Bu admin allaqachon o'chirilgan."
        )
        return

    await session.delete(admin)

    try:
        await session.commit()
    except SQLAlchemyError:
        await session.rollback()
        log.exception("Adminni o'chirishda xatolik")
        await cb.message.answer(
            "❌ Adminni o'chirishda xatolik yuz berdi."
        )
        return

    try:
        await bot.send_message(
            telegram_id,
            ADMIN_REMOVED,
        )
        notification = "📨 Adminlik bekor qilingani haqida xabar yuborildi."
    except TelegramAPIError as exc:
        log.warning(
            "O'chirilgan admin %s ga xabar yuborilmadi: %s",
            telegram_id,
            exc,
        )
        notification = (
            "⚠️ Admin o'chirildi, ammo xabar yetkazilmadi."
        )

    await cb.message.answer(
        f"✅ Admin o'chirildi: {telegram_id}\n\n"
        f"{notification}",
        reply_markup=management_kb(),
    )


@router.callback_query(F.data == "owner:cancel")
async def cancel_admin_action(cb: CallbackQuery):
    await cb.answer()

    await cb.message.answer(
        "Amal bekor qilindi.",
        reply_markup=management_kb(),
    )
