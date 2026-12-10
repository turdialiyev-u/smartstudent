from __future__ import annotations

from aiogram import F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import BaseFilter, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select

from app.bot.filters.admin import IsOwner
from app.bot.keyboards.owner_chat import owner_chat_active_kb, owner_chat_menu, owner_chat_user_kb
from app.database.models import OwnerChatMessage, User
from app.database.repositories import owner_chat as repo
from app.localization.texts import MENU_TEXTS

router = Router()
MEDIA = F.photo | F.video | F.document | F.voice | F.audio | F.animation | F.sticker | F.video_note

class OwnerChatForm(StatesGroup):
    search = State()
    write = State()

@router.callback_query(IsOwner(), F.data == "och:menu")
async def menu(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    await state.clear()
    await cb.message.answer("Shaxsiy chatlar", reply_markup=owner_chat_menu())

@router.callback_query(IsOwner(), F.data == "och:list")
async def list_chats(cb: CallbackQuery, session, settings):
    await cb.answer()
    chats = await repo.list_active_chats(session, settings.admin_id)
    if not chats:
        await cb.message.answer("Faol chatlar yo'q.")
    for chat in chats:
        user = await session.get(User, chat.user_id)
        if user:
            await cb.message.answer(f"Chat #{chat.id} | {user.first_name} | ID: {user.telegram_id}", reply_markup=owner_chat_active_kb(chat.id))

@router.callback_query(IsOwner(), F.data == "och:search")
async def search_start(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    await state.set_state(OwnerChatForm.search)
    await cb.message.answer("Ro'yxatdan o'tgan foydalanuvchining Telegram ID raqamini yuboring. Bekor qilish: /admin")

@router.message(IsOwner(), OwnerChatForm.search, F.text)
async def search_user(message: Message, state: FSMContext, session):
    value = (message.text or "").strip()
    if not value.isascii() or not value.isdecimal():
        await message.answer("Faqat Telegram ID raqamini kiriting.")
        return
    user = await session.scalar(select(User).where(User.telegram_id == int(value)))
    if not user:
        await message.answer("Foydalanuvchi topilmadi.")
        return
    await state.clear()
    await message.answer(f"{user.first_name} | ID: {user.telegram_id}", reply_markup=owner_chat_user_kb(user.telegram_id))

@router.callback_query(IsOwner(), F.data.startswith("och:start:"))
async def start_chat(cb: CallbackQuery, session, settings, bot):
    await cb.answer()
    value = cb.data.removeprefix("och:start:")
    if not value.isdecimal():
        return
    user = await session.scalar(select(User).where(User.telegram_id == int(value)))
    if not user:
        await cb.message.answer("Foydalanuvchi topilmadi.")
        return
    existing = await repo.get_active_chat(session, user.id)
    if not existing:
        try:
            await bot.send_message(user.telegram_id, "SmartStudent egasi siz bilan shaxsiy suhbat boshladi. Shu botga oddiy xabar yuborib javob berishingiz mumkin. Menyu tugmalari odatdagidek ishlaydi.")
        except TelegramAPIError:
            await cb.message.answer("Foydalanuvchiga xabar yetkazilmadi. Chat ochilmadi.")
            return
    chat = await repo.start_chat(session, user.id, settings.admin_id)
    await session.commit()
    await cb.message.answer(f"Chat #{chat.id} faol. Xabar yozish tugmasini bosing yoki foydalanuvchi xabariga Reply qiling.", reply_markup=owner_chat_active_kb(chat.id))

@router.callback_query(IsOwner(), F.data.startswith("och:write:"))
async def write_start(cb: CallbackQuery, state: FSMContext, session, settings):
    await cb.answer()
    value = cb.data.removeprefix("och:write:")
    chat = await repo.get_chat_by_id(session, int(value)) if value.isdecimal() else None
    if not chat or not chat.is_active or chat.owner_telegram_id != settings.admin_id:
        await cb.message.answer("Chat faol emas.")
        return
    await state.set_state(OwnerChatForm.write)
    await state.update_data(owner_chat_id=chat.id)
    await cb.message.answer(f"Chat #{chat.id} uchun matn yoki media yuboring. Yuborgandan so'ng yana yozish uchun tugmani qayta bosing. Bekor qilish: /admin")

async def send_owner_message(message: Message, session, bot, settings, chat_id: int):
    chat = await repo.get_chat_by_id(session, chat_id)
    if not chat or not chat.is_active or chat.owner_telegram_id != settings.admin_id:
        await message.answer("Chat faol emas.")
        return
    user = await session.get(User, chat.user_id)
    if not user:
        await message.answer("Foydalanuvchi topilmadi.")
        return
    try:
        await bot.copy_message(chat_id=user.telegram_id, from_chat_id=message.chat.id, message_id=message.message_id)
    except TelegramAPIError:
        await message.answer("Xabar yetkazilmadi. Foydalanuvchi botni bloklagan bo'lishi mumkin.")
        return
    await repo.save_message(session, chat.id, "owner", message.content_type, message.text or message.caption, message.message_id)
    await session.commit()
    await message.answer("Xabar yetkazildi.", reply_markup=owner_chat_active_kb(chat.id))

@router.message(IsOwner(), OwnerChatForm.write, F.text | MEDIA)
async def owner_write(message: Message, state: FSMContext, session, bot, settings):
    data = await state.get_data()
    await state.clear()
    await send_owner_message(message, session, bot, settings, data.get("owner_chat_id", -1))

@router.message(IsOwner(), StateFilter(None), F.reply_to_message, F.text | MEDIA)
async def owner_reply(message: Message, session, bot, settings):
    original_id = message.reply_to_message.message_id
    record = await session.scalar(select(OwnerChatMessage).where(OwnerChatMessage.direction == "user", OwnerChatMessage.telegram_message_id == original_id).order_by(OwnerChatMessage.id.desc()))
    if not record:
        return
    await send_owner_message(message, session, bot, settings, record.chat_id)

@router.callback_query(IsOwner(), F.data.startswith("och:close:"))
async def close_chat(cb: CallbackQuery, session, settings, bot):
    await cb.answer()
    value = cb.data.removeprefix("och:close:")
    chat = await repo.get_chat_by_id(session, int(value)) if value.isdecimal() else None
    if not chat or chat.owner_telegram_id != settings.admin_id:
        await cb.message.answer("Chat topilmadi.")
        return
    closed = await repo.close_chat(session, chat.id, settings.admin_id)
    await session.commit()
    if closed:
        user = await session.get(User, chat.user_id)
        if user:
            try:
                await bot.send_message(user.telegram_id, "SmartStudent egasi shaxsiy suhbatni yakunladi.")
            except TelegramAPIError:
                pass
    await cb.message.answer("Chat yakunlandi." if closed else "Chat avval yakunlangan.")

class HasActiveOwnerChat(BaseFilter):
    async def __call__(self, message: Message, session, settings, user) -> bool:
        if user is None or message.from_user.id == settings.admin_id:
            return False
        if message.text and (message.text in MENU_TEXTS or message.text.startswith("/")):
            return False
        chat = await repo.get_active_chat(session, user.id)
        return bool(chat and chat.owner_telegram_id == settings.admin_id)

@router.message(StateFilter(None), HasActiveOwnerChat(), F.text | MEDIA)
async def user_message(message: Message, session, settings, bot, user):
    if user is None or message.from_user.id == settings.admin_id:
        return
    if message.text and (message.text in MENU_TEXTS or message.text.startswith("/")):
        return
    chat = await repo.get_active_chat(session, user.id)
    if not chat or chat.owner_telegram_id != settings.admin_id:
        return
    try:
        await bot.send_message(settings.admin_id, f"Shaxsiy chat #{chat.id} | {user.first_name} | ID: {user.telegram_id}\nQuyidagi xabarga Reply qilib javob bering:")
        copied = await bot.copy_message(chat_id=settings.admin_id, from_chat_id=message.chat.id, message_id=message.message_id)
    except TelegramAPIError:
        await message.answer("Xabar yetkazilmadi. Keyinroq qayta urinib ko'ring.")
        return
    # telegram_message_id: Owner chatiga nusxalangan xabarning IDsi.
    await repo.save_message(session, chat.id, "user", message.content_type, message.text or message.caption, copied.message_id)
    await session.commit()
    await message.answer("Xabaringiz yetkazildi.")
