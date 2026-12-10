
from __future__ import annotations

from pathlib import Path
import re

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

from app.services.ai.base import Chapter, EssayContent
from app.services.ai.mock import DEMO_NOTICE
from app.services.documents.cover import CoverInfo


# ==========================================
# 1. HUJJAT TILLARI
# ==========================================

L = {
    "uz": {
        "toc": "MUNDARIJA",
        "intro": "KIRISH",
        "concl": "XULOSA",
        "refs": "FOYDALANILGAN ADABIYOTLAR",
        "work": "MUSTAQIL ISH",
        "subj": "Fan",
        "student": "Bajardi",
        "group": "Guruh",
        "teacher": "Tekshirdi",
        "unverified": "(tekshirilmagan manba)",
        "no_refs": "Manbalar ro'yxati taqdim etilmagan.",
        "toc_hint": (
            "Mundarijani yangilash uchun Word'da "
            "Ctrl+A, so'ng F9 bosing."
        ),
    },
    "ru": {
        "toc": "СОДЕРЖАНИЕ",
        "intro": "ВВЕДЕНИЕ",
        "concl": "ЗАКЛЮЧЕНИЕ",
        "refs": "СПИСОК ИСПОЛЬЗОВАННОЙ ЛИТЕРАТУРЫ",
        "work": "САМОСТОЯТЕЛЬНАЯ РАБОТА",
        "subj": "Дисциплина",
        "student": "Выполнил(а)",
        "group": "Группа",
        "teacher": "Проверил(а)",
        "unverified": "(непроверенный источник)",
        "no_refs": "Список источников не предоставлен.",
        "toc_hint": (
            "Для обновления содержания нажмите "
            "Ctrl+A, затем F9 в Word."
        ),
    },
}


# ==========================================
# 2. SHRIFTNI SOZLASH
# ==========================================

def _set_font(run, size=14, bold=False):
    run.font.name = "Times New Roman"
    run.font.size = Pt(size)
    run.bold = bold

    rpr = run._element.get_or_add_rPr()
    fonts = rpr.rFonts

    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.insert(0, fonts)

    for key in ("ascii", "hAnsi", "eastAsia", "cs"):
        fonts.set(qn(f"w:{key}"), "Times New Roman")


# ==========================================
# 3. WORD MAYDONLARI
# ==========================================

def _add_field(paragraph, instruction, placeholder=""):
    run = paragraph.add_run()

    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")

    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = instruction

    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")

    text = OxmlElement("w:t")
    text.text = placeholder

    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")

    for element in (begin, instr, separate, text, end):
        run._r.append(element)

    _set_font(run, 10)


def _add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)

    _add_field(paragraph, "PAGE", "1")


def _add_toc(paragraph, language="uz"):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
    paragraph.paragraph_format.line_spacing = 1.5
    paragraph.paragraph_format.space_after = Pt(6)

    placeholder = (
        "Обновите содержание"
        if language == "ru"
        else "Mundarijani yangilang"
    )

    _add_field(
        paragraph,
        'TOC \\o "1-3" \\h \\z \\u',
        placeholder,
    )


# ==========================================
# 4. ASOSIY MATN
# ==========================================

def _add_body_paragraph(doc, text):
    p = doc.add_paragraph()

    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.first_line_indent = Cm(1.25)
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.widow_control = True

    run = p.add_run(str(text))
    _set_font(run, 14)

    return p


# ==========================================
# 5. SARLAVHALAR
# ==========================================

def _add_heading(doc, text, level=1):
    level = min(max(level, 1), 3)

    heading = doc.add_heading(str(text), level=level)

    heading.alignment = WD_ALIGN_PARAGRAPH.LEFT
    heading.paragraph_format.keep_with_next = True
    heading.paragraph_format.keep_together = True
    heading.paragraph_format.line_spacing = 1.5

    heading.paragraph_format.space_before = Pt(
        12 if level == 1 else 8
    )
    heading.paragraph_format.space_after = Pt(6)

    font_size = 16 if level == 1 else 14

    for run in heading.runs:
        _set_font(run, font_size, True)

    return heading


# ==========================================
# 6. BOBLAR VA KICHIK BO'LIMLAR
# ==========================================

def _add_chapter(doc, chapter: Chapter, level=1):
    _add_heading(doc, chapter.title, level)

    for paragraph in chapter.paragraphs:
        _add_body_paragraph(doc, paragraph)

    for subsection in chapter.subsections:
        _add_chapter(doc, subsection, level + 1)


# ==========================================
# 7. DOCX HUJJATINI YARATISH
# ==========================================

def _ss_clean_plan_title(value):
    title = str(value or "").strip()
    # "Глава 1.", "1-bob.", "1. 1-bob." va boshqa prefikslar
    for _ in range(8):
        before = title
        title = re.sub(r"^\s*\d+\s*[.)]\s*", "", title)
        title = re.sub(r"^\s*(?:глава|chapter)\s*\d+\s*[.:)–—-]*\s*", "", title, flags=re.I)
        title = re.sub(r"^\s*\d+\s*[-–—.]?\s*(?:bob|боб)\s*[.:)–—-]*\s*", "", title, flags=re.I)
        if title == before:
            break
    return title.strip(" .:–—-")

def build_docx(
    c: EssayContent,
    path: str | Path,
    *,
    university: str = "",
    student: str = "",
    group: str = "",
    faculty: str = "",
    department: str = "",
    teacher: str = "",
    city: str = "",
    year: str = "",
) -> Path:

    language = c.language if c.language in L else "uz"
    t = L[language]

    # Universal titul varaq ma'lumotlari
    cover = CoverInfo(
        university=university,
        faculty=faculty,
        department=department,
        student=student,
        group=group,
        teacher=teacher,
        city=city,
        year=year,
    )

    doc = Document()

    # ==========================================
    # 8. A4 SAHIFA VA HOSHIYALAR
    # ==========================================

    section = doc.sections[0]

    section.page_width = Cm(21)
    section.page_height = Cm(29.7)

    section.top_margin = Cm(2)
    section.bottom_margin = Cm(2)
    section.left_margin = Cm(3)
    section.right_margin = Cm(1.5)

    section.header_distance = Cm(1)
    section.footer_distance = Cm(1)

    # Birinchi sahifada raqam ko'rinmaydi
    section.different_first_page_header_footer = True

    # ==========================================
    # 9. ASOSIY MATN USLUBI
    # ==========================================

    normal = doc.styles["Normal"]

    normal.font.name = "Times New Roman"
    normal.font.size = Pt(14)

    normal.paragraph_format.alignment = (
        WD_ALIGN_PARAGRAPH.JUSTIFY
    )
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_after = Pt(0)
    normal.paragraph_format.widow_control = True

    # ==========================================
    # 10. SARLAVHA USLUBLARI
    # ==========================================

    heading_settings = {
        "Heading 1": 16,
        "Heading 2": 14,
        "Heading 3": 14,
    }

    for style_name, font_size in heading_settings.items():
        style = doc.styles[style_name]

        style.font.name = "Times New Roman"
        style.font.size = Pt(font_size)
        style.font.bold = True
        style.font.color.rgb = None

        style.paragraph_format.alignment = (
            WD_ALIGN_PARAGRAPH.LEFT
        )
        style.paragraph_format.keep_with_next = True
        style.paragraph_format.space_before = Pt(12)
        style.paragraph_format.space_after = Pt(6)
        style.paragraph_format.line_spacing = 1.5

    # ==========================================
    # 11. MARKAZGA YOZISH FUNKSIYASI
    # ==========================================

    def center(text, size=14, bold=False):
        p = doc.add_paragraph()

        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(8)
        p.paragraph_format.line_spacing = 1.5

        run = p.add_run(str(text))
        _set_font(run, size, bold)

        return p

    # ==========================================
    # 12. UNIVERSAL TITUL VARAG'I
    # ==========================================

    # Universitet, fakultet va kafedra
    for value in (
        cover.university,
        cover.faculty,
        cover.department,
    ):
        if value:
            center(value.upper(), 14, True)

    # Sarlavhadan oldingi masofa
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(55)

    # Mustaqil ish nomi
    center(t["work"], 20, True)

    # Fan nomi
    center(f'{t["subj"]}: {c.subject}', 16)

    # Mavzu
    center(f'Mavzu: {c.topic}', 18, True)

    # Talaba ma'lumotlarini pastroqqa tushirish
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(112)

    # Guruh, Bajardi va Qabul qildi — o'ng tomonda
    def right_info(value):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.left_indent = Cm(10)
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_after = Pt(8)
        p.paragraph_format.line_spacing = 1.5

        run = p.add_run(value)
        _set_font(run, 14)
        return p

    if cover.group:
        right_info(f"Guruh: {cover.group}")

    if cover.student:
        right_info(f"Bajardi: {cover.student}")

    if cover.teacher:
        teacher_name = str(cover.teacher).strip()
        teacher_name = re.sub(
            r"^(?:O['‘ʻ`]qituvchi|Ўқитувчи|Учитель)\s*:\s*",
            "",
            teacher_name,
            flags=re.IGNORECASE,
        )
        right_info(f"Qabul qildi: {teacher_name}")

    # Shahar va yil
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(58)

    if cover.city:
        center(f"{cover.city} — {cover.year}", 14)
    else:
        center(cover.year, 14)

    doc.add_page_break()

    # ==========================================
    # 13. MUNDARIJA
    # ==========================================

    center("REJA" if language == "uz" else "ПЛАН", 16, True)

    titles = [_ss_clean_plan_title(ch.title) for ch in c.chapters]
    titles = [title for title in titles if title]
    plan_titles = [t["intro"]] + titles[:3] + [t["concl"]]

    for number, title in enumerate(plan_titles, 1):
        paragraph = doc.add_paragraph()
        paragraph.paragraph_format.left_indent = Cm(1)
        paragraph.paragraph_format.first_line_indent = Cm(0)
        paragraph.paragraph_format.space_after = Pt(12)
        _set_font(paragraph.add_run(f"{number}. {title}"), 14)

    doc.add_page_break()

    # ==========================================
    # ==========================================
    # 14. KIRISH
    # ==========================================

    _add_heading(doc, t["intro"], 1)

    for paragraph in c.introduction:
        _add_body_paragraph(doc, paragraph)

    # ==========================================
    # 15. ASOSIY QISM
    # ==========================================

    for chapter in c.chapters:
        _add_chapter(doc, chapter)

    # ==========================================
    # 16. XULOSA
    # ==========================================

    _add_heading(doc, t["concl"], 1)

    for paragraph in c.conclusion:
        _add_body_paragraph(doc, paragraph)

    # ==========================================
    # 17. FOYDALANILGAN ADABIYOTLAR
    # ==========================================

    _add_heading(doc, t["refs"], 1)

    if not c.references:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

        run = p.add_run(t["no_refs"])
        _set_font(run, 14)

    else:
        for index, reference in enumerate(
            c.references,
            1,
        ):
            text = f"{index}. {reference.text}"

            if not reference.verified:
                text += f" {t['unverified']}"

            p = doc.add_paragraph()

            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.left_indent = Cm(0.5)
            p.paragraph_format.first_line_indent = Cm(-0.5)
            p.paragraph_format.line_spacing = 1.5
            p.paragraph_format.space_after = Pt(6)
            p.paragraph_format.widow_control = True

            run = p.add_run(text)
            _set_font(run, 14)

    # ==========================================
    # 18. SAHIFA RAQAMLARI
    # ==========================================

    footer = section.footer.paragraphs[0]
    _add_page_number(footer)

    # ==========================================
    # 19. WORD MAYDONLARINI YANGILASH
    # ==========================================

    settings = doc.settings.element

    update_fields = OxmlElement("w:updateFields")
    update_fields.set(qn("w:val"), "true")

    settings.append(update_fields)

    # ==========================================
    # 20. FAYLNI SAQLASH
    # ==========================================

    path = Path(path)
    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    doc.save(path)

    return path
