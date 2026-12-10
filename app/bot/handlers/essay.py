
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message

from app.bot.handlers.flow import submit_order
from app.bot.keyboards.common import cancel_kb
from app.localization.texts import MENU_TEXTS, t, texts
from app.services.orders import ESSAY
from app.utils.validators import clean_text, parse_pages
from aiogram.filters import StateFilter

router = Router()

PAGES_MIN = 1
PAGES_MAX = 30

TXT = (F.text, ~F.text.in_(MENU_TEXTS))


# ==========================================
# 1. MUSTAQIL ISH HOLATLARI
# ==========================================

class EssayForm(StatesGroup):
    subject = State()
    topic = State()
    pages = State()

    university = State()
    faculty = State()
    department = State()

    student = State()
    group = State()
    teacher = State()

    city = State()
    year = State()


# ==========================================
# 2. YORDAMCHI FUNKSIYALAR
# ==========================================

def optional(message: Message) -> str | None:
    if message.text in texts("btn_skip"):
        return ""

    return clean_text(message.text, 2, 120)


def ask_optional_text(language: str, uz: str, ru: str) -> str:
    return ru if language == "ru" else uz


async def next_optional(
    message: Message,
    state: FSMContext,
    user,
    field: str,
    next_state: State,
    question_uz: str,
    question_ru: str,
):
    value = optional(message)

    if value is None:
        return await message.answer(
            t(user.language, "bad_text")
        )

    await state.update_data(**{field: value})
    await state.set_state(next_state)

    await message.answer(
        ask_optional_text(
            user.language,
            question_uz,
            question_ru,
        ),
        reply_markup=cancel_kb(user.language, True, back=True),
    )

# ==========================================
# ORTGA QAYTISH
# ==========================================

ESSAY_STEPS = [
    EssayForm.subject,
    EssayForm.topic,
    EssayForm.pages,
    EssayForm.university,
    EssayForm.faculty,
    EssayForm.department,
    EssayForm.student,
    EssayForm.group,
    EssayForm.teacher,
    EssayForm.city,
    EssayForm.year,
]

ESSAY_QUESTIONS = [
    "ask_subject",
    "ask_topic",
    "ask_pages",
    "ask_university",
]

BACK_TEXTS = ("⬅️ Ortga qaytish", "⬅️ Назад")


@router.message(StateFilter(EssayForm), F.text.in_(BACK_TEXTS))
async def essay_back(message: Message, state: FSMContext, user):
    current = await state.get_state()

    step_names = [step.state for step in ESSAY_STEPS]

    if current not in step_names:
        return

    index = step_names.index(current)

    if index == 0:
        return await message.answer(
            t(user.language, "ask_subject"),
            reply_markup=cancel_kb(user.language),
        )

    previous = ESSAY_STEPS[index - 1]
    await state.set_state(previous)

    questions = [
        t(user.language, "ask_subject"),
        t(user.language, "ask_topic"),
        t(user.language, "ask_pages", lo=PAGES_MIN, hi=PAGES_MAX),
        t(user.language, "ask_university"),
        ask_optional_text(user.language, "Fakultet nomini kiriting:", "Введите название факультета:"),
        ask_optional_text(user.language, "Kafedra nomini kiriting:", "Введите название кафедры:"),
        ask_optional_text(user.language, "Talabaning ism-familiyasini kiriting:", "Введите имя и фамилию студента:"),
        ask_optional_text(user.language, "Guruh raqamini kiriting:", "Введите номер группы:"),
        ask_optional_text(user.language, "Tekshiruvchi o'qituvchining ism-familiyasini kiriting:", "Введите имя и фамилию преподавателя:"),
        ask_optional_text(user.language, "Shahar nomini kiriting:", "Введите название города:"),
        ask_optional_text(user.language, "Yilni kiriting (masalan, 2026):", "Введите год (например, 2026):"),
    ]

    await message.answer(
        questions[index - 1],
        reply_markup=cancel_kb(
            user.language,
            optional=(index - 1 >= 3),
            back=(index - 1 > 0),
        ),
    )


# ==========================================
# 3. MUSTAQIL ISHNI BOSHLASH
# ==========================================

@router.message(F.text.in_(texts("btn_essay")))
async def essay_start(
    message: Message,
    state: FSMContext,
    user,
):
    await state.clear()

    await state.set_state(EssayForm.subject)

    await message.answer(
        t(user.language, "ask_subject"),
        reply_markup=cancel_kb(user.language),
    )


# ==========================================
# 4. FAN
# ==========================================

@router.message(EssayForm.subject, *TXT)
async def e_subject(
    message: Message,
    state: FSMContext,
    user,
):
    value = clean_text(message.text)

    if not value:
        return await message.answer(
            t(user.language, "bad_text")
        )

    await state.update_data(subject=value)
    await state.set_state(EssayForm.topic)

    await message.answer(
        t(user.language, "ask_topic")
    )


# ==========================================
# 5. MAVZU
# ==========================================

@router.message(EssayForm.topic, *TXT)
async def e_topic(
    message: Message,
    state: FSMContext,
    user,
):
    value = clean_text(message.text)

    if not value:
        return await message.answer(
            t(user.language, "bad_text")
        )

    await state.update_data(topic=value)
    await state.set_state(EssayForm.pages)

    await message.answer(
        t(
            user.language,
            "ask_pages",
            lo=PAGES_MIN,
            hi=PAGES_MAX,
        )
    )


# ==========================================
# 6. SAHIFALAR SONI
# ==========================================

@router.message(EssayForm.pages, *TXT)
async def e_pages(
    message: Message,
    state: FSMContext,
    user,
):
    pages = parse_pages(
        message.text,
        PAGES_MIN,
        PAGES_MAX,
    )

    if pages is None:
        return await message.answer(
            t(
                user.language,
                "bad_pages",
                lo=PAGES_MIN,
                hi=PAGES_MAX,
            )
        )

    await state.update_data(pages=pages)
    await state.set_state(EssayForm.university)

    await message.answer(
        t(user.language, "ask_university"),
        reply_markup=cancel_kb(user.language, True, back=True),
    )


# ==========================================
# 7. UNIVERSITET
# ==========================================

@router.message(EssayForm.university, *TXT)
async def e_university(
    message: Message,
    state: FSMContext,
    user,
):
    await next_optional(
        message,
        state,
        user,
        "university",
        EssayForm.faculty,
        "Fakultet nomini kiriting:",
        "Введите название факультета:",
    )


# ==========================================
# 8. FAKULTET
# ==========================================

@router.message(EssayForm.faculty, *TXT)
async def e_faculty(
    message: Message,
    state: FSMContext,
    user,
):
    await next_optional(
        message,
        state,
        user,
        "faculty",
        EssayForm.department,
        "Kafedra nomini kiriting:",
        "Введите название кафедры:",
    )


# ==========================================
# 9. KAFEDRA
# ==========================================

@router.message(EssayForm.department, *TXT)
async def e_department(
    message: Message,
    state: FSMContext,
    user,
):
    await next_optional(
        message,
        state,
        user,
        "department",
        EssayForm.student,
        "Talabaning ism-familiyasini kiriting:",
        "Введите имя и фамилию студента:",
    )


# ==========================================
# 10. TALABA
# ==========================================

@router.message(EssayForm.student, *TXT)
async def e_student(
    message: Message,
    state: FSMContext,
    user,
):
    await next_optional(
        message,
        state,
        user,
        "student",
        EssayForm.group,
        "Guruh raqamini kiriting:",
        "Введите номер группы:",
    )


# ==========================================
# 11. GURUH
# ==========================================

@router.message(EssayForm.group, *TXT)
async def e_group(
    message: Message,
    state: FSMContext,
    session,
    bot,
    settings,
    ai,
    payments,
    user,
):
    await next_optional(
        message,
        state,
        user,
        "group",
        EssayForm.teacher,
        "Tekshiruvchi o'qituvchining ism-familiyasini kiriting:",
        "Введите имя и фамилию преподавателя:",
    )


# ==========================================
# 12. TEKSHIRUVCHI
# ==========================================

@router.message(EssayForm.teacher, *TXT)
async def e_teacher(
    message: Message,
    state: FSMContext,
    user,
):
    await next_optional(
        message,
        state,
        user,
        "teacher",
        EssayForm.city,
        "Shahar nomini kiriting:",
        "Введите название города:",
    )


# ==========================================
# 13. SHAHAR
# ==========================================

@router.message(EssayForm.city, *TXT)
async def e_city(
    message: Message,
    state: FSMContext,
    user,
):
    await next_optional(
        message,
        state,
        user,
        "city",
        EssayForm.year,
        "Yilni kiriting (masalan, 2026):",
        "Введите год (например, 2026):",
    )


# ==========================================
# 14. YIL VA BUYURTMANI YUBORISH
# ==========================================

@router.message(EssayForm.year, *TXT)
async def e_year(
    message: Message,
    state: FSMContext,
    session,
    bot,
    settings,
    ai,
    payments,
    user,
):
    value = optional(message)

    if value is None:
        return await message.answer(
            t(user.language, "bad_text")
        )

    # Yil ixtiyoriy. Kiritilmasa,
    # CoverInfo avtomatik joriy yilni oladi.
    if value and (
        not value.isdigit()
        or len(value) != 4
        or not 1900 <= int(value) <= 2100
    ):
        return await message.answer(
            ask_optional_text(
                user.language,
                "Yilni 4 ta raqam bilan kiriting yoki o'tkazib yuboring.",
                "Введите год четырьмя цифрами или пропустите.",
            )
        )

    await state.update_data(year=value)

    data = await state.get_data()

    await state.clear()

    await submit_order(
        bot,
        settings,
        ai,
        session,
        payments,
        user,
        ESSAY,
        data,
    )

