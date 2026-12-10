
from __future__ import annotations
import re

from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    KeepTogether,
)
from reportlab.platypus.tableofcontents import TableOfContents

from app.services.ai.base import Chapter, EssayContent
from app.services.ai.mock import DEMO_NOTICE
from app.services.documents.cover import CoverInfo
from app.services.documents.docx_builder import L
from app.utils.fonts import register_fonts


# ==========================================
# 1. PDF HUJJAT SHABLONI
# ==========================================

class SmartStudentPDF(BaseDocTemplate):

    def __init__(self, path):
        super().__init__(
            path,
            pagesize=A4,
            leftMargin=3 * cm,
            rightMargin=1.5 * cm,
            topMargin=2 * cm,
            bottomMargin=2 * cm,
        )

        frame = Frame(
            self.leftMargin,
            self.bottomMargin,
            self.width,
            self.height,
            id="main_frame",
        )

        self.addPageTemplates([
            PageTemplate(
                id="main",
                frames=[frame],
                onPage=self.draw_footer,
            )
        ])

    # Birinchi sahifada raqam ko'rsatilmaydi
    def draw_footer(self, canvas, doc):
        if doc.page > 1:
            canvas.saveState()
            canvas.setFont("SS-Regular", 10)
            canvas.drawCentredString(
                A4[0] / 2,
                1.1 * cm,
                str(doc.page),
            )
            canvas.restoreState()

    # Mundarija uchun sarlavhalarni yig'ish
    def afterFlowable(self, flowable):
        if isinstance(flowable, Paragraph):
            style = flowable.style.name

            if style in ("SS-H1", "SS-H2"):
                level = 0 if style == "SS-H1" else 1
                text = flowable.getPlainText()

                key = (
                    f"heading-{self.page}-"
                    f"{len(text)}-{level}"
                )

                self.canv.bookmarkPage(key)

                self.notify(
                    "TOCEntry",
                    (level, text, self.page, key),
                )


# ==========================================
# 2. PDF HUJJATINI YARATISH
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

def build_pdf(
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

    # Shriftlarni ro'yxatdan o'tkazish
    regular, bold = register_fonts()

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

    # ==========================================
    # 3. MATN USLUBLARI
    # ==========================================

    body = ParagraphStyle(
        "SS-Body",
        fontName=regular,
        fontSize=13,
        leading=20,
        alignment=TA_JUSTIFY,
        firstLineIndent=1.25 * cm,
        spaceAfter=6,
    )

    h1 = ParagraphStyle(
        "SS-H1",
        fontName=bold,
        fontSize=16,
        leading=22,
        spaceBefore=14,
        spaceAfter=10,
        keepWithNext=True,
    )

    h2 = ParagraphStyle(
        "SS-H2",
        fontName=bold,
        fontSize=14,
        leading=19,
        spaceBefore=10,
        spaceAfter=7,
        keepWithNext=True,
    )

    center = ParagraphStyle(
        "SS-Center",
        fontName=regular,
        fontSize=14,
        leading=21,
        alignment=TA_CENTER,
        spaceAfter=8,
    )

    center_bold = ParagraphStyle(
        "SS-Center-Bold",
        parent=center,
        fontName=bold,
        fontSize=18,
        leading=25,
    )

    center_small = ParagraphStyle(
        "SS-Center-Small",
        parent=center,
        fontSize=10,
        leading=14,
    )

    # XML belgilarini xavfsiz yozish
    def P(text, style):
        return Paragraph(
            escape(str(text)),
            style,
        )

    story = []

    # ==========================================
    # 4. TITUL SAHIFASI
    # ==========================================

    # Universitet, fakultet, kafedra
    for value in (
        cover.university,
        cover.faculty,
        cover.department,
    ):
        if value:
            story.append(P(value.upper(), center_bold))

    story.append(Spacer(1, 2 * cm))

    # Mustaqil ish
    story.append(P(t["work"], center_bold))
    story.append(Spacer(1, 12))

    # Fan
    story.append(
        P(f'{t["subj"]}: {c.subject}', center)
    )

    story.append(Spacer(1, 12))

    # Mavzu
    topic_label = "Mavzu" if language == "uz" else "Тема"
    story.append(
        P(f"{topic_label}: {c.topic}", center_bold)
    )

    # O'ng tomondagi ma'lumotlar
    right_style = ParagraphStyle(
        "SS-Cover-Right",
        fontName=regular,
        fontSize=14,
        leading=21,
        leftIndent=9 * cm,
        spaceAfter=8,
    )

    story.append(Spacer(1, 3 * cm))

    if language == "uz":
        details = [
            ("Guruh", cover.group),
            ("Bajardi", cover.student),
            ("Qabul qildi", cover.teacher),
        ]
    else:
        details = [
            ("Группа", cover.group),
            ("Выполнил(а)", cover.student),
            ("Принял(а)", cover.teacher),
        ]

    import re

    for label, value in details:
        if not value:
            continue

        value = str(value).strip()

        if label in ("Qabul qildi", "Принял(а)"):
            value = re.sub(
                r"^(?:(?:Tekshirdi|O['‘ʻ`]qituvchi|"
                r"Ўқитувчи|Учитель|Преподаватель|"
                r"Teacher|Qabul qildi|Принял\\(а\\))"
                r"\\s*:\\s*)+",
                "",
                value,
                flags=re.IGNORECASE,
            )

        story.append(
            P(f"{label}: {value}", right_style)
        )

    # Shahar va yil
    story.append(Spacer(1, 2.5 * cm))

    city_year = (
        f"{cover.city} — {cover.year}"
        if cover.city else str(cover.year)
    )

    if city_year.strip():
        story.append(P(city_year, center))

    story.append(PageBreak())

    # ==========================================
    # 5. REJA
    # ==========================================

    story.append(
        P("REJA" if language == "uz" else "ПЛАН", center_bold)
    )
    story.append(Spacer(1, 20))

    import re

    def clean_plan_title(title):
        title = str(title).strip()

        # 1-bob, 2-bob, 3-bob, 1.1 kabi prefikslarni tozalash
        title = re.sub(
            r"^\s*\d+\s*[-.]?\s*(?:bob|глава)\s*[.:—-]?\s*",
            "",
            title,
            flags=re.IGNORECASE,
        )

        title = re.sub(
            r"^\s*\d+(?:\.\d+)*[.)]?\s+",
            "",
            title,
        )

        return title.strip()

    # Reja: Kirish + 3 ta bob + Xulosa
    # REJA: Kirish + uchta mavzu bandi + Xulosa
    titles = [_ss_clean_plan_title(ch.title) for ch in c.chapters]
    titles = [title for title in titles if title]
    plan_titles = [t["intro"]] + titles[:3] + [t["concl"]]

    plan_style = ParagraphStyle(
        "SS-Plan",
        fontName=regular,
        fontSize=14,
        leading=22,
        leftIndent=1 * cm,
        spaceAfter=12,
    )

    for index, title in enumerate(plan_titles, 1):
        story.append(P(f"{index}. {title}", plan_style))

    story.append(PageBreak())

    # ==========================================
    # 6. KIRISH
    # ==========================================

    story.append(
        P(t["intro"], h1)
    )

    for paragraph in c.introduction:
        story.append(
            P(paragraph, body)
        )

    # ==========================================
    # 7. ASOSIY BOBLAR
    # ==========================================

    def add_chapter(chapter: Chapter, level=1):
        style = h1 if level == 1 else h2

        story.append(
            P(chapter.title, style)
        )

        for paragraph in chapter.paragraphs:
            story.append(
                P(paragraph, body)
            )

        for subsection in chapter.subsections:
            add_chapter(
                subsection,
                level + 1,
            )

    for chapter in c.chapters:
        add_chapter(chapter)

    # ==========================================
    # 8. XULOSA
    # ==========================================

    story.append(
        P(t["concl"], h1)
    )

    for paragraph in c.conclusion:
        story.append(
            P(paragraph, body)
        )

    # ==========================================
    # 9. FOYDALANILGAN ADABIYOTLAR
    # ==========================================

    story.append(
        P(t["refs"], h1)
    )

    if not c.references:
        story.append(
            P(t["no_refs"], body)
        )

    else:
        for index, reference in enumerate(
            c.references,
            1,
        ):
            text = f"{index}. {reference.text}"

            if not reference.verified:
                text += f" {t['unverified']}"

            story.append(
                P(text, body)
            )

    # ==========================================
    # 10. PDF FAYLNI SAQLASH
    # ==========================================

    path = Path(path)
    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    pdf = SmartStudentPDF(str(path))
    pdf.multiBuild(story)

    return path
