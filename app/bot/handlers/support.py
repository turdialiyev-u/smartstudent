from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from app.bot.keyboards.common import cancel_kb, main_menu, single_kb
from app.database.repositories.support import add_support
from app.localization.texts import MENU_TEXTS, t, texts
from app.services.notifier import Notifier
from app.utils.validators import clean_text

router = Router()


class SupportForm(StatesGroup):
    text = State()


MEDIA_FILTER = (
    F.photo
    | F.video
    | F.animation
    | F.sticker
    | F.document
    | F.voice
    | F.video_note
    | F.audio
)


@router.message(F.text.in_(texts("btn_help")))
async def help_menu(message: Message, state: FSMContext, user):
    await state.clear()
    await message.answer(
        t(user.language, "help"),
        reply_markup=single_kb(
            t(user.language, "help_btn"),
            "support:new",
        ),
    )


@router.callback_query(F.data == "support:new")
async def support_new(cb: CallbackQuery, state: FSMContext, user):
    await cb.answer()
    await state.set_state(SupportForm.text)
    await cb.message.answer(
        t(user.language, "ask_support"),
        reply_markup=cancel_kb(user.language),
    )


@router.message(SupportForm.text, F.text, ~F.text.in_(MENU_TEXTS))
async def support_text(
    message: Message,
    state: FSMContext,
    session,
    bot,
    settings,
    user,
):
    value = clean_text(message.text, 2, 1500)

    if not value:
        return await message.answer(t(user.language, "bad_text"))

    await add_support(session, user.id, "user", value)
    await state.clear()

    await Notifier(bot, settings).support(user, value)

    await message.answer(
        t(user.language, "support_sent"),
        reply_markup=main_menu(user.language),
    )


@router.message(SupportForm.text, MEDIA_FILTER)
async def support_media(
    message: Message,
    state: FSMContext,
    session,
    bot,
    settings,
    user,
):
    notifier = Notifier(bot, settings)

    sent = await notifier.support_media(user, message)

    if not sent:
        return await message.answer(
            "Xabarni adminga yuborishda xatolik yuz berdi. "
            "Iltimos, qayta urinib ko'ring."
        )

    await add_support(
        session,
        user.id,
        "user",
        f"[Media xabar: {message.content_type}]",
    )

    await state.clear()

    await message.answer(
        t(user.language, "support_sent"),
        reply_markup=main_menu(user.language),
    )