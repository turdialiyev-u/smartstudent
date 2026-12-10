from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from sqlalchemy import func, select
from app.bot.keyboards.common import single_kb
from app.database.models import Order
from app.database.repositories import orders as repo
from app.localization.texts import t, texts

router = Router()


@router.message(F.text.in_(texts("btn_profile")))
async def profile(message: Message, state: FSMContext, session, settings, user):
    await state.clear()
    l = user.language
    used = (await repo.get_usage(session, user.id)).free_used
    left = await repo.free_left(session, user.id, settings.free_limit)
    orders = await session.scalar(select(func.count()).select_from(Order).where(Order.user_id == user.id)) or 0
    pcount, psum = await repo.paid_total(session, user.id)
    text = t(l, "profile", name=user.first_name or "-", tid=user.telegram_id, uname=f"@{user.username}" if user.username else "-",
             date=user.registered_at.strftime("%d.%m.%Y"), lang_name={"uz": "O'zbekcha", "ru": "Русский"}[l],
             used=used, limit=settings.free_limit, left=left, orders=orders, pcount=pcount, psum=psum)
    await message.answer(text, reply_markup=single_kb(t(l, "change_lang"), "chlang"))
