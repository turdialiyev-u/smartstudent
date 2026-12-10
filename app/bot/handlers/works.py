from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from app.bot.handlers.flow import deliver, send_order_files, show_payment
from app.bot.keyboards.common import STATUS_KEY, single_kb, works_kb
from app.database.repositories import orders as repo
from app.localization.texts import t, texts

router = Router()


@router.message(F.text.in_(texts("btn_works")))
async def my_works(message: Message, state: FSMContext, session, user):
    await state.clear()
    orders = await repo.list_for_user(session, user.id, 10)
    if not orders:
        return await message.answer(t(user.language, "works_empty"))
    await message.answer(t(user.language, "works_title"), reply_markup=works_kb(user.language, orders))



@router.callback_query(F.data.startswith("work:"))
async def open_work(cb: CallbackQuery, session, bot, user, payments):
    await cb.answer()

    l = user.language

    order = await repo.get_by_public(
        session,
        cb.data.split(":", 1)[1],
        user.id,
    )

    if order is None:
        return await cb.message.answer(
            t(l, "order_not_found")
        )

    if order.status == "done":
        await send_order_files(
            bot, session, user, order
        )

    elif order.status == "awaiting_payment":
        await show_payment(
            bot,
            session,
            payments,
            user,
            order,
        )

    elif order.status == "failed":
        pay = await repo.payment_of(
            session, order.id
        )

        if pay and pay.status == "paid":
            await cb.message.answer(
                t(l, "failed_paid"),
                reply_markup=single_kb(
                    t(l, "retry_btn"),
                    f"retry:{order.public_id}",
                ),
            )
        else:
            await cb.message.answer(
                t(l, "failed_free_info")
            )

    else:
        await cb.message.answer(
            f"{order.public_id}: "
            f"{t(l, STATUS_KEY[order.status])}"
        )




@router.callback_query(F.data.startswith("retry:"))
async def retry_order(
    cb: CallbackQuery,
    session,
    bot,
    settings,
    ai,
    user,
):
    """To'langan va xatolik bilan tugagan buyurtmani qayta boshlaydi."""
    from sqlalchemy import update
    from app.database.models import Order

    await cb.answer()

    public_id = cb.data.split(":", 1)[1]

    order = await repo.get_by_public(
        session, public_id, user.id
    )

    if order is None:
        await cb.message.answer(
            t(user.language, "order_not_found")
        )
        return

    pay = await repo.payment_of(session, order.id)

    if pay is None or pay.status != "paid":
        await cb.message.answer(
            t(user.language, "order_not_found")
        )
        return

    # Faqat failed holatidan queued holatiga o'tkazamiz.
    result = await session.execute(
        update(Order)
        .where(
            Order.id == order.id,
            Order.status == "failed",
        )
        .values(
            status="queued",
            error=None,
        )
        .execution_options(synchronize_session="fetch")
    )

    if result.rowcount != 1:
        await session.rollback()
        await cb.message.answer(
            "Bu buyurtma allaqachon qayta ishga tushirilgan "
            "yoki uning holati mos emas."
        )
        return

    await session.commit()

    await deliver(
        bot,
        settings,
        ai,
        session,
        user,
        order,
    )
