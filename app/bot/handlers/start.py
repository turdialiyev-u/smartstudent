from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from app.bot.keyboards.common import lang_kb, main_menu
from app.database.repositories import users as users_repo
from app.localization.texts import LANGS, t, texts
from app.services.notifier import Notifier

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, user):
    await state.clear()
    if user is None:  # birinchi marta: til tanlash
        await message.answer(t("uz", "choose_lang"), reply_markup=lang_kb())
        return
    await message.answer(t(user.language, "menu_hint"), reply_markup=main_menu(user.language))


@router.message(F.text.in_(texts("btn_cancel")))
async def cancel(message: Message, state: FSMContext, user):
    await state.clear()
    await message.answer(t(user.language, "cancelled"), reply_markup=main_menu(user.language))


@router.callback_query(F.data.startswith("lang:"))
async def pick_language(cb: CallbackQuery, state: FSMContext, session, bot, settings, user):
    lang = cb.data.split(":", 1)[1]
    await cb.answer()
    if lang not in LANGS:
        return
    await state.clear()
    if user is None:
        user, created = await users_repo.register(session, cb.from_user.id, cb.from_user.first_name, cb.from_user.username, lang)
        if user.language != lang:
            await users_repo.set_language(session, user, lang)
        if created:
            await Notifier(bot, settings).new_user(user)
        await cb.message.answer(t(lang, "welcome", name=user.first_name or "", free=settings.free_limit), reply_markup=main_menu(lang))
    else:
        await users_repo.set_language(session, user, lang)
        await cb.message.answer(t(lang, "lang_changed"), reply_markup=main_menu(lang))


@router.callback_query(F.data == "chlang")
async def change_language(cb: CallbackQuery):
    await cb.answer()
    await cb.message.answer(t("uz", "choose_lang"), reply_markup=lang_kb())
