from aiogram.types import InlineKeyboardButton as IB, InlineKeyboardMarkup as IM, KeyboardButton as KB, ReplyKeyboardMarkup as RM
from app.localization.texts import t

STATUS_KEY = {"awaiting_payment": "st_awaiting_payment", "queued": "st_queued", "generating": "st_generating", "done": "st_done", "failed": "st_failed"}


def main_menu(lang: str) -> RM:
    rows = [("btn_essay", "btn_slides"), ("btn_works", "btn_profile"), ("btn_premium", "btn_help")]
    return RM(keyboard=[[KB(text=t(lang, k)) for k in row] for row in rows], resize_keyboard=True)




def cancel_kb(
    lang: str,
    optional: bool = False,
    back: bool = False,
) -> RM:
    top_row = []

    if back:
        top_row.append(
            KB(
                text=(
                    "⬅️ Ortga qaytish"
                    if lang != "ru"
                    else "⬅️ Назад"
                )
            )
        )

    if optional:
        top_row.append(
            KB(text=t(lang, "btn_skip"))
        )

    cancel_row = [
        KB(text=t(lang, "btn_cancel"))
    ]

    keyboard = []

    if top_row:
        keyboard.append(top_row)

    keyboard.append(cancel_row)

    return RM(
        keyboard=keyboard,
        resize_keyboard=True,
    )




def lang_kb() -> IM:
    return IM(inline_keyboard=[[IB(text="🇺🇿 O'zbekcha", callback_data="lang:uz"), IB(text="🇷🇺 Русский", callback_data="lang:ru")]])


def count_kb() -> IM:
    return IM(inline_keyboard=[[IB(text=str(n), callback_data=f"scount:{n}") for n in (5, 10, 15, 20, 25, 30)]])


def design_kb(lang: str) -> IM:
    items = [("minimal", "design_minimal"), ("tech", "design_tech"), ("classic", "design_classic"), ("creative", "design_creative")]
    return IM(inline_keyboard=[[IB(text=t(lang, k), callback_data=f"sdesign:{v}")] for v, k in items])


def pay_kb(lang: str, public_id: str, simulate: bool) -> IM | None:
    if not simulate:
        return None
    return IM(inline_keyboard=[[IB(text=t(lang, "pay_btn_test"), callback_data=f"paytest:{public_id}")]])


def single_kb(text: str, data: str) -> IM:
    return IM(inline_keyboard=[[IB(text=text, callback_data=data)]])


def works_kb(lang: str, orders) -> IM:
    icon = {"essay": "📝", "slides": "📊"}
    return IM(inline_keyboard=[[IB(text=f"{icon[o.kind]} {o.public_id} · {t(lang, STATUS_KEY[o.status])}", callback_data=f"work:{o.public_id}")] for o in orders])
