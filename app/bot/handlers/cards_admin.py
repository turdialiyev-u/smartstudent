"""SmartStudent: Owner-only payment card and ledger administration."""
from __future__ import annotations

import re

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton as IB, InlineKeyboardMarkup as IM, Message
from sqlalchemy import func, select

from app.bot.filters.admin import IsOwner
from app.database.models import CardTransaction, PaymentCard

router = Router()
router.message.filter(IsOwner())
router.callback_query.filter(IsOwner())


class CardStates(StatesGroup):
    number = State()
    opening_balance = State()
    expense = State()
    adjustment = State()


def money(n: int) -> str:
    return f"{n:,}".replace(",", " ") + " so‘m"


def card_mask(number: str) -> str:
    return "•••• " + number[-4:]


def cards_kb() -> IM:
    return IM(inline_keyboard=[
        [IB(text="➕ Karta qo‘shish", callback_data="adm:card:add")],
        [IB(text="📋 Kartalar va qoldiqlar", callback_data="adm:card:list")],
    ])


def card_kb(card: PaymentCard) -> IM:
    return IM(inline_keyboard=[
        [IB(text="🔴 Faolsizlantirish" if card.is_active else "🟢 Faollashtirish",
            callback_data=f"adm:card:toggle:{card.id}")],
        [IB(text="➖ Xarajat", callback_data=f"adm:card:expense:{card.id}")],
        [IB(text="⚖️ Qoldiqni moslashtirish", callback_data=f"adm:card:adjust:{card.id}")],
        [IB(text="📜 Harakatlar tarixi", callback_data=f"adm:card:history:{card.id}")],
        [IB(text="⬅️ Kartalar", callback_data="adm:card:list")],
    ])


async def balance(session, card: PaymentCard) -> int:
    movement = await session.scalar(
        select(func.coalesce(func.sum(CardTransaction.amount), 0))
        .where(CardTransaction.card_id == card.id)
    )
    return int(card.opening_balance) + int(movement or 0)


@router.callback_query(F.data == "adm:cards")
async def cards_home(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    await cb.answer()
    await cb.message.answer(
        "💳 Kartalarni boshqarish\n\n"
        "Faqat Owner kartalarni va hisoblangan qoldiqni boshqaradi.\n"
        "Bot bankdagi haqiqiy qoldiqni mustaqil tekshira olmaydi.",
        reply_markup=cards_kb(),
    )


@router.callback_query(F.data == "adm:card:list")
async def cards_list(cb: CallbackQuery, session, state: FSMContext):
    await state.clear()
    await cb.answer()
    cards = (await session.scalars(select(PaymentCard).order_by(PaymentCard.id))).all()
    if not cards:
        await cb.message.answer("Hozircha karta qo‘shilmagan.", reply_markup=cards_kb())
        return
    lines = ["💳 Kartalar va hisoblangan qoldiqlar:"]
    buttons = []
    for card in cards:
        status = "🟢 Faol" if card.is_active else "⚪ Nofaol"
        lines.append(f"№{card.id} {card_mask(card.card_number)} — {status} — {money(await balance(session, card))}")
        buttons.append([IB(text=f"№{card.id} {card_mask(card.card_number)}", callback_data=f"adm:card:view:{card.id}")])
    buttons.append([IB(text="➕ Karta qo‘shish", callback_data="adm:card:add")])
    await cb.message.answer("\n".join(lines), reply_markup=IM(inline_keyboard=buttons))


@router.callback_query(F.data == "adm:card:add")
async def card_add(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    await state.set_state(CardStates.number)
    await cb.answer()
    await cb.message.answer("Yangi kartaning 16–19 xonali raqamini yuboring.\nBekor qilish: /admin")


@router.message(CardStates.number, F.text)
async def card_number(message: Message, state: FSMContext, session):
    number = re.sub(r"[ -]", "", message.text.strip())
    if not number.isascii() or not number.isdecimal() or not 16 <= len(number) <= 19:
        await message.answer("❌ Karta raqami 16–19 ta raqamdan iborat bo‘lishi kerak.")
        return
    existing = await session.scalar(select(PaymentCard.id).where(PaymentCard.card_number == number))
    if existing:
        await message.answer("Bu karta allaqachon mavjud. /admin orqali kartalarni ko‘ring.")
        await state.clear()
        return
    await state.update_data(card_number=number)
    await state.set_state(CardStates.opening_balance)
    await message.answer("Kartadagi boshlang‘ich qoldiqni so‘mda kiriting (masalan: 100000). Noma’lum bo‘lsa 0 yuboring.")
    # Karta raqami Telegram chatida qolmasligi uchun xabarni o‘chirishga urinib ko‘ramiz.
    try:
        await message.delete()
    except Exception:
        pass


@router.message(CardStates.opening_balance, F.text)
async def card_opening(message: Message, state: FSMContext, session):
    value = message.text.strip().replace(" ", "")
    if not value.isascii() or not value.isdecimal() or len(value) > 15:
        await message.answer("❌ 0 yoki musbat butun summa kiriting.")
        return
    data = await state.get_data()
    card = PaymentCard(card_number=data["card_number"], opening_balance=int(value), is_active=False)
    session.add(card)
    await session.commit()
    await state.clear()
    await message.answer(
        f"✅ Karta №{card.id} ({card_mask(card.card_number)}) qo‘shildi.\n"
        "Xavfsizlik uchun dastlab nofaol. Uni kartalar ro‘yxatidan faollashtiring.",
        reply_markup=cards_kb(),
    )


async def get_card(session, raw: str) -> PaymentCard | None:
    try:
        card_id = int(raw)
    except ValueError:
        return None
    return await session.get(PaymentCard, card_id)


@router.callback_query(F.data.startswith("adm:card:view:"))
async def card_view(cb: CallbackQuery, session):
    card = await get_card(session, cb.data.rsplit(":", 1)[-1])
    await cb.answer()
    if not card:
        await cb.message.answer("Karta topilmadi.")
        return
    await cb.message.answer(
        f"💳 Karta №{card.id} — {card_mask(card.card_number)}\n"
        f"Holat: {'Faol' if card.is_active else 'Nofaol'}\n"
        f"Boshlang‘ich qoldiq: {money(card.opening_balance)}\n"
        f"Hisoblangan qoldiq: {money(await balance(session, card))}",
        reply_markup=card_kb(card),
    )


@router.callback_query(F.data.startswith("adm:card:toggle:"))
async def card_toggle(cb: CallbackQuery, session):
    card = await get_card(session, cb.data.rsplit(":", 1)[-1])
    await cb.answer()
    if not card:
        await cb.message.answer("Karta topilmadi.")
        return
    card.is_active = not card.is_active
    await session.commit()
    await cb.message.answer(
        f"Karta №{card.id}: {'🟢 faol' if card.is_active else '⚪ nofaol'}.",
        reply_markup=card_kb(card),
    )


@router.callback_query(F.data.startswith("adm:card:expense:"))
async def expense_start(cb: CallbackQuery, session, state: FSMContext):
    card = await get_card(session, cb.data.rsplit(":", 1)[-1])
    await cb.answer()
    if not card:
        await cb.message.answer("Karta topilmadi.")
        return
    await state.set_state(CardStates.expense)
    await state.update_data(card_id=card.id)
    await cb.message.answer(f"№{card.id} kartadan sarflangan summani kiriting (so‘m). Bekor qilish: /admin")


@router.message(CardStates.expense, F.text)
async def expense_save(message: Message, state: FSMContext, session):
    raw = message.text.strip().replace(" ", "")
    if not raw.isascii() or not raw.isdecimal() or not 0 < len(raw) <= 15 or int(raw) <= 0:
        await message.answer("❌ Musbat butun summa kiriting.")
        return
    data = await state.get_data()
    card = await session.scalar(select(PaymentCard).where(PaymentCard.id == data["card_id"]).with_for_update())
    if not card:
        await state.clear()
        await message.answer("Karta topilmadi.")
        return
    amount = int(raw)
    current = await balance(session, card)
    if amount > current:
        await session.rollback()
        await message.answer(f"❌ Hisoblangan qoldiq {money(current)}. Undan ko‘p xarajat kiritib bo‘lmaydi.")
        return
    session.add(CardTransaction(card_id=card.id, kind="expense", amount=-amount,
                                created_by=message.from_user.id, note="Owner kiritgan xarajat"))
    await session.commit()
    await state.clear()
    await message.answer(f"✅ Xarajat: −{money(amount)}\nYangi hisoblangan qoldiq: {money(current - amount)}")


@router.callback_query(F.data.startswith("adm:card:adjust:"))
async def adjust_start(cb: CallbackQuery, session, state: FSMContext):
    card = await get_card(session, cb.data.rsplit(":", 1)[-1])
    await cb.answer()
    if not card:
        await cb.message.answer("Karta topilmadi.")
        return
    await state.set_state(CardStates.adjustment)
    await state.update_data(card_id=card.id)
    await cb.message.answer(
        f"№{card.id} uchun bankda ko‘rgan haqiqiy qoldiqni kiriting.\n"
        "Bot farqni alohida tuzatish amali sifatida saqlaydi. Bekor qilish: /admin"
    )


@router.message(CardStates.adjustment, F.text)
async def adjust_save(message: Message, state: FSMContext, session):
    raw = message.text.strip().replace(" ", "")
    if not raw.isascii() or not raw.isdecimal() or len(raw) > 15:
        await message.answer("❌ 0 yoki musbat butun summa kiriting.")
        return
    data = await state.get_data()
    card = await session.scalar(select(PaymentCard).where(PaymentCard.id == data["card_id"]).with_for_update())
    if not card:
        await state.clear()
        await message.answer("Karta topilmadi.")
        return
    target = int(raw)
    current = await balance(session, card)
    difference = target - current
    if difference:
        session.add(CardTransaction(card_id=card.id, kind="adjustment", amount=difference,
                                    created_by=message.from_user.id, note="Owner bank qoldig‘iga moslashtirdi"))
        await session.commit()
    await state.clear()
    await message.answer(f"✅ Hisoblangan qoldiq: {money(target)}\nTuzatish: {money(difference)}")


@router.callback_query(F.data.startswith("adm:card:history:"))
async def card_history(cb: CallbackQuery, session):
    card = await get_card(session, cb.data.rsplit(":", 1)[-1])
    await cb.answer()
    if not card:
        await cb.message.answer("Karta topilmadi.")
        return
    rows = (await session.scalars(
        select(CardTransaction).where(CardTransaction.card_id == card.id)
        .order_by(CardTransaction.id.desc()).limit(15)
    )).all()
    lines = [f"📜 №{card.id} {card_mask(card.card_number)} — oxirgi 15 ta amal:"]
    for row in rows:
        lines.append(f"{row.created_at:%d.%m.%Y %H:%M} | {row.kind} | {money(row.amount)} | {row.note}")
    await cb.message.answer("\n".join(lines) if rows else "Bu karta uchun pul harakatlari yo‘q.")
