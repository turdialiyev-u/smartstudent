
from aiogram.types import (
    InlineKeyboardButton as IB,
    InlineKeyboardMarkup as IM,
)


def owner_chat_menu() -> IM:
    return IM(
        inline_keyboard=[
            [
                IB(
                    text="📨 Faol chatlar",
                    callback_data="och:list",
                )
            ],
            [
                IB(
                    text="🔎 Foydalanuvchini qidirish",
                    callback_data="och:search",
                )
            ],
        ]
    )


def owner_chat_user_kb(telegram_id: int) -> IM:
    return IM(
        inline_keyboard=[
            [
                IB(
                    text="💬 Shaxsiy chat boshlash",
                    callback_data=f"och:start:{telegram_id}",
                )
            ]
        ]
    )


def owner_chat_active_kb(chat_id: int) -> IM:
    return IM(
        inline_keyboard=[
            [
                IB(
                    text="✉️ Xabar yozish",
                    callback_data=f"och:write:{chat_id}",
                )
            ],
            [
                IB(
                    text="🔒 Chatni yakunlash",
                    callback_data=f"och:close:{chat_id}",
                )
            ],
        ]
    )
