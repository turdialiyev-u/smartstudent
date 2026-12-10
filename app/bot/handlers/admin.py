
from __future__ import annotations

import asyncio
import logging

from aiogram import F, Router
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton as IB,
    InlineKeyboardMarkup as IM,
    Message,
)

from app.bot.filters.admin import IsAdmin
from app.database.repositories import (
    orders as orders_repo,
    users as users_repo,
    support as support_repo,
)
from app.localization.texts import t
from app.services.notifier import SERVICE, who


log = logging.getLogger(__name__)

router = Router()
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())

PAGE = 10

BROADCAST_TYPES = {
    "text",
    "photo",
    "video",
    "document",
    "animation",
    "audio",
}


class AdminStates(StatesGroup):
    search = State()
    msg = State()
    broadcast = State()


# ==========================================
# ADMIN PANEL
# ==========================================


def menu_kb(is_owner: bool = False) -> IM:
    rows = [
        ("📊 Statistika", "adm:stats"),
        ("👥 Foydalanuvchilar", "adm:users:0"),
        ("🔎 ID bo'yicha qidirish", "adm:search"),
        ("🆘 Murojaatlar", "adm:support"),
        ("📢 E'lon yuborish", "adm:bc"),
        ("🐞 Xatoliklar jurnali", "adm:errors"),
    ]

    if is_owner:
        rows.extend([
            ("💳 Kartalarni boshqarish", "adm:cards"),
            ("🎟 Promokodlarni boshqarish", "adm:promos"),
            ("👑 Adminlarni boshqarish", "adm:manage_admins"),
            ("💬 Owner shaxsiy chatlari", "och:menu"),
            ("💬 Owner shaxsiy chatlari", "och:menu"),
        ])

    return IM(
        inline_keyboard=[
            [IB(text=title, callback_data=callback)]
            for title, callback in rows
        ]
    )



async def user_card(session, settings, u) -> tuple[str, IM]:
    used = (await orders_repo.get_usage(session, u.id)).free_used
    orders = await orders_repo.list_for_user(session, u.id, 10)
    pcount, psum = await orders_repo.paid_total(session, u.id)

    lines = [
        (
            f"{o.public_id} | {SERVICE.get(o.kind)} | "
            f"{o.status} | "
            f"{'bepul' if o.is_free else str(o.price) + ' so‘m'} | "
            f"{o.topic[:40]}"
        )
        for o in orders
    ]

    text = (
        f"👤 {who(u)}\n"
        f"Til: {u.language}\n"
        f"Ro'yxatdan o'tgan: "
        f"{u.registered_at:%d.%m.%Y %H:%M}\n"
        f"Oxirgi faollik: "
        f"{u.last_active_at:%d.%m.%Y %H:%M}\n"
        f"Bepul: {used}/{settings.free_limit}\n"
        f"To'lovlar: {pcount} ta, {psum} so'm\n\n"
        "Buyurtmalar tarixi:\n"
        + ("\n".join(lines) or "—")
    )

    kb = IM(
        inline_keyboard=[
            [
                IB(
                    text="✉️ Xabar yuborish",
                    callback_data=f"adm:msg:{u.telegram_id}",
                )
            ]
        ]
    )

    return text, kb


@router.message(Command("admin"))
async def admin_panel(
    message: Message,
    state: FSMContext,
    settings,
):
    await state.clear()

    is_owner = (
        message.from_user is not None
        and message.from_user.id == settings.admin_id
    )

    await message.answer(
        "🛠 SmartStudent — Admin panel",
        reply_markup=menu_kb(is_owner),
    )


@router.callback_query(F.data == "adm:manage_admins")
async def manage_admins(
    cb: CallbackQuery,
    settings,
):
    if cb.from_user.id != settings.admin_id:
        await cb.answer(
            "Bu bo'lim faqat Owner uchun.",
            show_alert=True,
        )
        return

    await cb.answer()

    await cb.message.answer(
        "👑 Adminlarni boshqarish uchun /admins "
        "buyrug'ini yuboring."
    )


# ==========================================
# STATISTIKA
# ==========================================

@router.callback_query(F.data == "adm:stats")
async def stats(cb: CallbackQuery, session):
    await cb.answer()

    s = await support_repo.collect_stats(session)

    await cb.message.answer(
        "📊 Statistika\n\n"
        f"👥 Foydalanuvchilar: {s['users']}\n"
        f"🆕 Yangi (24 soat / 7 kun): "
        f"{s['new_24h']} / {s['new_7d']}\n"
        f"🔥 Faol (7 kun): {s['active_7d']}\n\n"
        f"🧾 Buyurtmalar: {s['orders']}\n"
        f"✅ Muvaffaqiyatli generatsiyalar: "
        f"{s['done']} (bepul: {s['free_orders']})\n"
        f"❌ Xato: {s['failed']}\n"
        f"💳 To'lov kutilmoqda: {s['awaiting']}\n\n"
        f"💰 To'lovlar: {s['paid_count']} ta, "
        f"jami {s['paid_sum']} so'm"
    )


# ==========================================
# FOYDALANUVCHILAR
# ==========================================

@router.callback_query(F.data.startswith("adm:users:"))
async def users_list(
    cb: CallbackQuery,
    session,
):
    await cb.answer()

    try:
        page = max(0, int(cb.data.split(":")[2]))
    except (ValueError, IndexError):
        return

    total = await users_repo.count_users(session)

    users = await users_repo.list_users(
        session,
        page * PAGE,
        PAGE,
    )

    rows = [
        [
            IB(
                text=f"{u.first_name[:20]} · {u.telegram_id}",
                callback_data=f"adm:user:{u.telegram_id}",
            )
        ]
        for u in users
    ]

    nav = []

    if page > 0:
        nav.append(
            IB(
                text="⬅️",
                callback_data=f"adm:users:{page - 1}",
            )
        )

    if (page + 1) * PAGE < total:
        nav.append(
            IB(
                text="➡️",
                callback_data=f"adm:users:{page + 1}",
            )
        )

    if nav:
        rows.append(nav)

    await cb.message.answer(
        f"👥 Foydalanuvchilar ({total}), "
        f"sahifa {page + 1}",
        reply_markup=IM(inline_keyboard=rows),
    )


@router.callback_query(F.data.startswith("adm:user:"))
async def user_detail(
    cb: CallbackQuery,
    session,
    settings,
):
    await cb.answer()

    try:
        telegram_id = int(cb.data.split(":")[2])
    except (ValueError, IndexError):
        return

    u = await users_repo.get_by_tg(session, telegram_id)

    if not u:
        await cb.message.answer("Foydalanuvchi topilmadi.")
        return

    text, kb = await user_card(session, settings, u)

    await cb.message.answer(text, reply_markup=kb)


# ==========================================
# ID ORQALI QIDIRISH
# ==========================================

@router.callback_query(F.data == "adm:search")
async def search_start(
    cb: CallbackQuery,
    state: FSMContext,
):
    await cb.answer()

    await state.set_state(AdminStates.search)

    await cb.message.answer(
        "🔎 Telegram ID ni yuboring.\n"
        "Bekor qilish: /admin"
    )


@router.message(
    AdminStates.search,
    F.text,
    ~F.text.startswith("/"),
)
async def search_do(
    message: Message,
    state: FSMContext,
    session,
    settings,
):
    value = message.text.strip()

    u = (
        await users_repo.get_by_tg(session, int(value))
        if value.isascii() and value.isdecimal()
        else None
    )

    if not u:
        await message.answer(
            "Foydalanuvchi topilmadi. "
            "To'g'ri Telegram ID yuboring."
        )
        return

    await state.clear()

    text, kb = await user_card(session, settings, u)

    await message.answer(text, reply_markup=kb)


# ==========================================
# BITTA FOYDALANUVCHIGA XABAR
# ==========================================

@router.callback_query(F.data.startswith("adm:msg:"))
async def msg_start(
    cb: CallbackQuery,
    state: FSMContext,
):
    await cb.answer()

    try:
        target = int(cb.data.split(":")[2])
    except (ValueError, IndexError):
        return

    await state.set_state(AdminStates.msg)
    await state.update_data(target=target)

    await cb.message.answer(
        "✍️ Foydalanuvchiga yuboriladigan "
        "xabarni yozing.\n\n"
        "Matn, rasm, video yoki fayl yuborishingiz mumkin.\n"
        "Bekor qilish: /admin"
    )


@router.message(
    AdminStates.msg,
    F.text,
    ~F.text.startswith("/"),
)
async def msg_send(
    message: Message,
    state: FSMContext,
    session,
    bot,
):
    target = (await state.get_data()).get("target")

    await state.clear()

    u = (
        await users_repo.get_by_tg(session, target)
        if target
        else None
    )

    if not u:
        await message.answer("Foydalanuvchi topilmadi.")
        return

    try:
        await bot.send_message(
            u.telegram_id,
            t(
                u.language,
                "support_from_admin",
                text=message.text,
            ),
        )

    except TelegramAPIError as exc:
        await message.answer(
            f"❌ Xabar yuborilmadi: {exc}"
        )
        return

    await support_repo.add_support(
        session,
        u.id,
        "admin",
        message.text,
    )

    await support_repo.mark_answered(session, u.id)

    await support_repo.log_event(
        session,
        "action",
        f"admin -> {u.telegram_id}: {message.text[:200]}",
    )

    await session.commit()

    await message.answer("✅ Xabar yuborildi.")


ADMIN_MEDIA_FILTER = (
    F.photo
    | F.video
    | F.animation
    | F.sticker
    | F.document
    | F.voice
    | F.video_note
    | F.audio
)


@router.message(AdminStates.msg, ADMIN_MEDIA_FILTER)
async def msg_send_media(
    message: Message,
    state: FSMContext,
    session,
    bot,
):
    data = await state.get_data()
    target = data.get("target")

    u = (
        await users_repo.get_by_tg(session, target)
        if target
        else None
    )

    if not u:
        await state.clear()
        await message.answer("Foydalanuvchi topilmadi.")
        return

    try:
        await bot.send_message(
            u.telegram_id,
            "✉️ Admin sizga media xabar yubordi:",
        )

        await bot.copy_message(
            chat_id=u.telegram_id,
            from_chat_id=message.chat.id,
            message_id=message.message_id,
        )

    except TelegramAPIError as exc:
        await message.answer(
            f"❌ Media xabar yuborilmadi: {exc}"
        )
        return

    await state.clear()

    await support_repo.add_support(
        session,
        u.id,
        "admin",
        f"[Admin media javobi: {message.content_type}]",
    )

    await support_repo.mark_answered(session, u.id)

    await support_repo.log_event(
        session,
        "action",
        f"admin media -> {u.telegram_id}: "
        f"{message.content_type}",
    )

    await session.commit()

    await message.answer(
        "✅ Media xabar foydalanuvchiga yuborildi."
    )


# ==========================================
# MUROJAATLAR
# ==========================================

@router.callback_query(F.data == "adm:support")
async def support_list(
    cb: CallbackQuery,
    session,
):
    await cb.answer()

    rows = await support_repo.open_requests(session)

    if not rows:
        await cb.message.answer(
            "Javob kutayotgan murojaatlar yo'q."
        )
        return

    for m, u in rows:
        await cb.message.answer(
            f"🆘 {who(u)}\n"
            f"{m.created_at:%d.%m %H:%M}\n\n"
            f"{m.text}",
            reply_markup=IM(
                inline_keyboard=[
                    [
                        IB(
                            text="✉️ Javob berish",
                            callback_data=f"adm:msg:{u.telegram_id}",
                        )
                    ]
                ]
            ),
        )


# ==========================================
# OMMAVIY XABAR YUBORISH
# ==========================================

@router.callback_query(F.data == "adm:bc")
async def bc_start(
    cb: CallbackQuery,
    state: FSMContext,
):
    await cb.answer()

    await state.clear()
    await state.set_state(AdminStates.broadcast)

    await cb.message.answer(
        "📢 Ommaviy xabar yuborish\n\n"
        "Barcha foydalanuvchilarga yuboriladigan "
        "xabarni jo'nating.\n\n"
        "📝 Matn\n"
        "🖼 Rasm\n"
        "🎬 Video\n"
        "📄 PDF, DOCX va boshqa fayllar\n"
        "🎵 Audio yoki GIF\n\n"
        "Rasm, video va fayllarga izoh yozish mumkin.\n\n"
        "Bekor qilish: /admin"
    )


@router.message(AdminStates.broadcast)
async def bc_preview(
    message: Message,
    state: FSMContext,
    session,
    bot,
):
    if message.text and message.text.startswith("/"):
        return

    if message.media_group_id:
        await message.answer(
            "⚠️ Albomlar hozircha qo'llab-quvvatlanmaydi.\n"
            "Bitta rasm yoki video yuboring."
        )
        return

    if message.content_type not in BROADCAST_TYPES:
        await message.answer(
            "❌ Bu xabar turini yuborib bo'lmaydi.\n"
            "Matn, rasm, video, audio yoki fayl yuboring."
        )
        return

    await state.update_data(
        broadcast_chat_id=message.chat.id,
        broadcast_message_id=message.message_id,
        broadcast_type=message.content_type,
        broadcast_ready=False,
    )

    total = await users_repo.count_users(session)

    await message.answer(
        "👁 Xabar oldindan ko'rinishi:"
    )

    try:
        await bot.copy_message(
            chat_id=message.chat.id,
            from_chat_id=message.chat.id,
            message_id=message.message_id,
        )

    except TelegramAPIError:
        await message.answer(
            "❌ Xabar nusxasini yaratib bo'lmadi."
        )
        return

    await state.update_data(broadcast_ready=True)

    await message.answer(
        "📢 Ommaviy xabar\n\n"
        f"👥 Qabul qiluvchilar: {total} ta\n"
        f"📦 Xabar turi: {message.content_type}\n\n"
        "Ushbu xabar barcha foydalanuvchilarga "
        "yuborilsinmi?",
        reply_markup=IM(
            inline_keyboard=[
                [
                    IB(
                        text="✅ Yuborish",
                        callback_data="adm:bc:yes",
                    ),
                    IB(
                        text="❌ Bekor qilish",
                        callback_data="adm:bc:no",
                    ),
                ]
            ]
        ),
    )


@router.callback_query(
    F.data.in_({"adm:bc:yes", "adm:bc:no"})
)
async def bc_confirm(
    cb: CallbackQuery,
    state: FSMContext,
    session,
    bot,
):
    await cb.answer()

    data = await state.get_data()

    if cb.data == "adm:bc:no":
        await state.clear()
        await cb.message.answer(
            "❌ Ommaviy xabar bekor qilindi."
        )
        return

    if not data.get("broadcast_ready"):
        await cb.message.answer(
            "⚠️ Xabar topilmadi. Jarayonni qayta boshlang."
        )
        return

    source_chat = data.get("broadcast_chat_id")
    source_message = data.get("broadcast_message_id")

    if not source_chat or not source_message:
        await cb.message.answer(
            "❌ Xabar ma'lumotlari mavjud emas."
        )
        return

    await state.clear()

    telegram_ids = await users_repo.all_telegram_ids(session)

    total = len(telegram_ids)

    await cb.message.answer(
        "🚀 Ommaviy xabar yuborish boshlandi.\n"
        f"👥 Jami foydalanuvchilar: {total}"
    )

    success = 0
    failed = 0

    for telegram_id in telegram_ids:
        try:
            await bot.copy_message(
                chat_id=telegram_id,
                from_chat_id=source_chat,
                message_id=source_message,
            )

            success += 1

        except TelegramRetryAfter as exc:
            await asyncio.sleep(exc.retry_after + 1)

            try:
                await bot.copy_message(
                    chat_id=telegram_id,
                    from_chat_id=source_chat,
                    message_id=source_message,
                )

                success += 1

            except TelegramAPIError:
                failed += 1

        except TelegramAPIError:
            failed += 1

        await asyncio.sleep(0.05)

    admin_id = cb.from_user.id

    await support_repo.log_event(
        session,
        "action",
        (
            f"broadcast admin={admin_id} "
            f"type={data.get('broadcast_type')} "
            f"total={total} "
            f"success={success} "
            f"failed={failed}"
        ),
    )

    await session.commit()

    await cb.message.answer(
        "📊 Ommaviy xabar natijasi\n\n"
        f"👥 Jami: {total}\n"
        f"✅ Yuborildi: {success}\n"
        f"❌ Yuborilmadi: {failed}\n\n"
        f"👤 Admin ID: {admin_id}"
    )


# ==========================================
# XATOLIKLAR JURNALI
# ==========================================

@router.callback_query(F.data == "adm:errors")
async def errors_log(
    cb: CallbackQuery,
    session,
):
    await cb.answer()

    logs = await support_repo.recent_logs(
        session,
        "error",
        10,
    )

    lines = [
        f"{x.created_at:%d.%m %H:%M} — {x.details[:300]}"
        for x in logs
    ]

    await cb.message.answer(
        "🐞 Oxirgi xatoliklar:\n\n"
        + ("\n\n".join(lines) or "Xatolik yo'q ✅")
    )
