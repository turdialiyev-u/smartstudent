
from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.filters import StateFilter
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from app.bot.handlers.flow import submit_order
from app.bot.keyboards.common import cancel_kb, count_kb, design_kb
from app.localization.texts import MENU_TEXTS, t, texts
from app.services.orders import SLIDES
from app.utils.validators import clean_text


router = Router()

BACK_TEXTS = (
    "⬅️ Ortga qaytish",
    "⬅️ Назад",
)

TXT = (
    F.text,
    ~F.text.in_(MENU_TEXTS),
    ~F.text.in_(BACK_TEXTS),
)

DESIGNS = (
    "minimal",
    "tech",
    "classic",
    "creative",
)


# ==========================================
# 1. SLAYD YARATISH BOSQICHLARI
# ==========================================

class SlidesForm(StatesGroup):
    subject = State()
    topic = State()
    count = State()
    student = State()
    design = State()


STEPS = (
    SlidesForm.subject,
    SlidesForm.topic,
    SlidesForm.count,
    SlidesForm.student,
    SlidesForm.design,
)


# ==========================================
# 2. FOYDALANUVCHIDAN SO'RALADIGAN MA'LUMOT
# ==========================================

QUESTIONS = {
    SlidesForm.student.state: (
        "Tayyorlagan talabaning ism-familiyasini kiriting:",
        "Введите имя и фамилию автора презентации:",
    ),
}


def question(lang: str, step: State) -> str:

    if step == SlidesForm.subject:
        return t(lang, "ask_subject")

    if step == SlidesForm.topic:
        return t(lang, "ask_s_topic")

    if step == SlidesForm.count:
        return t(lang, "ask_s_count")

    if step == SlidesForm.design:
        return t(lang, "ask_s_design")

    uz, ru = QUESTIONS[step.state]

    return ru if lang == "ru" else uz


# ==========================================
# 3. KEYINGI BOSQICHGA O'TISH
# ==========================================

async def ask_step(
    message: Message,
    state: FSMContext,
    user,
    step: State,
) -> None:

    await state.set_state(step)

    index = STEPS.index(step)

    optional = step == SlidesForm.student

    if step == SlidesForm.count:
        await message.answer(
            question(user.language, step),
            reply_markup=count_kb(),
        )
        return

    if step == SlidesForm.design:
        await message.answer(
            question(user.language, step),
            reply_markup=design_kb(user.language),
        )
        return

    await message.answer(
        question(user.language, step),
        reply_markup=cancel_kb(
            user.language,
            optional=optional,
            back=index > 0,
        ),
    )


# ==========================================
# 4. SLAYD YARATISHNI BOSHLASH
# ==========================================

@router.message(F.text.in_(texts("btn_slides")))
async def slides_start(
    message: Message,
    state: FSMContext,
    user,
):
    await state.clear()

    await ask_step(
        message,
        state,
        user,
        SlidesForm.subject,
    )


# ==========================================
# 5. ORQAGA QAYTISH
# ==========================================

@router.message(
    F.text.in_(BACK_TEXTS),
    StateFilter(*STEPS),
)
async def slides_back(
    message: Message,
    state: FSMContext,
    user,
):
    current = await state.get_state()

    states = [
        step.state
        for step in STEPS
    ]

    if current not in states:
        return

    index = states.index(current)

    previous = STEPS[max(index - 1, 0)]

    await ask_step(
        message,
        state,
        user,
        previous,
    )


# ==========================================
# 6. FAN NOMINI QABUL QILISH
# ==========================================

@router.message(SlidesForm.subject, *TXT)
async def s_subject(
    message: Message,
    state: FSMContext,
    user,
):
    value = clean_text(message.text)

    if not value:
        await message.answer(
            t(user.language, "bad_text")
        )
        return

    await state.update_data(
        subject=value
    )

    await ask_step(
        message,
        state,
        user,
        SlidesForm.topic,
    )


# ==========================================
# 7. MAVZUNI QABUL QILISH
# ==========================================

@router.message(SlidesForm.topic, *TXT)
async def s_topic(
    message: Message,
    state: FSMContext,
    user,
):
    value = clean_text(message.text)

    if not value:
        await message.answer(
            t(user.language, "bad_text")
        )
        return

    await state.update_data(
        topic=value
    )

    await ask_step(
        message,
        state,
        user,
        SlidesForm.count,
    )


# ==========================================
# 8. SLAYDLAR SONINI TANLASH
# ==========================================

@router.callback_query(
    SlidesForm.count,
    F.data.startswith("scount:"),
)
async def s_count(
    cb: CallbackQuery,
    state: FSMContext,
    user,
):
    await cb.answer()

    number = cb.data.split(":", 1)[1]

    if not number.isdigit() or not 2 <= int(number) <= 30:
        await cb.message.answer(
            "⚠️ Slaydlar soni 2 dan 30 tagacha bo'lishi kerak."
            if user.language != "ru"
            else "⚠️ Количество слайдов должно быть от 2 до 30."
        )
        return

    await state.update_data(
        slide_count=int(number)
    )

    await ask_step(
        cb.message,
        state,
        user,
        SlidesForm.student,
    )




@router.message(SlidesForm.count, F.text)
async def s_count_text(message: Message, state: FSMContext, user):
    value = (message.text or "").strip()

    if not value.isdigit() or not 2 <= int(value) <= 30:
        await message.answer(
            "⚠️ Iltimos, 2 dan 30 tagacha butun son kiriting."
            if user.language != "ru"
            else "⚠️ Введите целое число от 2 до 30."
        )
        return

        return
    await state.update_data(slide_count=int(value))
    await ask_step(message, state, user, SlidesForm.student)

# ==========================================
# 9. TAYYORLADI - ISM FAMILIYA
# ==========================================

@router.message(SlidesForm.student, *TXT)
async def s_student(
    message: Message,
    state: FSMContext,
    user,
):
    if message.text in texts("btn_skip"):
        value = ""

    else:
        value = clean_text(
            message.text,
            2,
            120,
        )

        if value is None:
            await message.answer(
                t(user.language, "bad_text")
            )
            return

    await state.update_data(
        student=value
    )

    await ask_step(
        message,
        state,
        user,
        SlidesForm.design,
    )


# ==========================================
# 10. DIZAYN TANLASH VA BUYURTMA
# ==========================================

@router.callback_query(
    SlidesForm.design,
    F.data.startswith("sdesign:"),
)
async def s_design(
    cb: CallbackQuery,
    state: FSMContext,
    session,
    bot,
    settings,
    ai,
    payments,
    user,
):
    await cb.answer()

    design = cb.data.split(":", 1)[1]

    if design not in DESIGNS:
        return

    data = await state.get_data()

    await state.clear()

    await submit_order(
        bot,
        settings,
        ai,
        session,
        payments,
        user,
        SLIDES,
        {
            **data,
            "design": design,
        },
    )
