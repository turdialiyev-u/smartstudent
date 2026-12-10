
from __future__ import annotations

from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

from app.utils.fonts import register_fonts
from .pptx_builder import all_slides
from .themes import THEMES


W, H = 960, 540


def build_slides_pdf(
    c,
    path: str | Path,
    design: str = "minimal",
) -> Path:

    regular, bold = register_fonts()
    theme = THEMES.get(design, THEMES["minimal"])

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    pdf = canvas.Canvas(str(path), pagesize=(W, H))

    def color(value):
        return HexColor("#" + value)

    def rectangle(x, y, width, height, fill, radius=0):
        pdf.setFillColor(color(fill))

        if radius:
            pdf.roundRect(
                x, y, width, height, radius,
                fill=1, stroke=0,
            )
        else:
            pdf.rect(
                x, y, width, height,
                fill=1, stroke=0,
            )

    def wrapped_lines(lines, font, size, width):
        result = []

        for line in lines:
            parts = simpleSplit(
                str(line),
                font,
                size,
                width,
            )
            result.extend(parts or [""])

        return result

    def draw_text(
        lines,
        x,
        y,
        width,
        max_height,
        size,
        font,
        text_color,
        leading_factor=1.35,
        min_size=11,
        gap=5,
    ):
        if isinstance(lines, str):
            lines = [lines]

        lines = [str(line) for line in lines]

        if not lines:
            return y

        # Matn belgilangan balandlikka sig'ishi uchun
        # shrift hajmini kerak bo'lsa kichraytiramiz.
        current_size = size

        while current_size > min_size:
            wrapped = wrapped_lines(
                lines, font, current_size, width
            )

            leading = current_size * leading_factor
            required = len(wrapped) * leading + gap

            if required <= max_height:
                break

            current_size -= 1

        wrapped = wrapped_lines(
            lines, font, current_size, width
        )

        leading = current_size * leading_factor

        pdf.setFillColor(color(text_color))
        pdf.setFont(font, current_size)

        for line in wrapped:
            if y < 20:
                break

            pdf.drawString(x, y, line)
            y -= leading

        return y

    def background():
        rectangle(0, 0, W, H, theme.bg)
        rectangle(0, 0, 18, H, theme.accent)

    def footer(number):
        pdf.setStrokeColor(color(theme.secondary))
        pdf.setLineWidth(0.7)
        pdf.line(55, 38, W - 55, 38)

        pdf.setFillColor(color(theme.secondary))
        pdf.setFont(regular, 10)
        pdf.drawRightString(
            W - 55, 19, str(number)
        )


    def cover_slide(item):
        background()

        rectangle(
            65, 55, 820, 430,
            theme.card,
            radius=20,
        )

        rectangle(
            95, 95, 7, 345,
            theme.accent,
            radius=3,
        )

        university = getattr(c, "university", "").strip()
        faculty = getattr(c, "faculty", "").strip()
        department = getattr(c, "department", "").strip()
        student = getattr(c, "student", "").strip()
        group = getattr(c, "group", "").strip()
        teacher = getattr(c, "teacher", "").strip()

        # Universitet, fakultet va kafedra
        header = [
            value for value in (
                university,
                faculty,
                department,
            )
            if value
        ]

        if header:
            draw_text(
                header,
                125, 445,
                700, 100,
                16,
                bold,
                theme.title,
                min_size=11,
                leading_factor=1.25,
            )

        # Taqdimot mavzusi
        draw_text(
            item.title,
            125, 320,
            700, 110,
            34,
            bold,
            theme.title,
            min_size=20,
            leading_factor=1.2,
        )

        # Fan nomi
        draw_text(
            "Fan: " + c.subject,
            125, 225,
            700, 55,
            17,
            regular,
            theme.text,
            min_size=12,
        )

        # Talaba, guruh va o'qituvchi
        details = []

        if student:
            label = (
                "Подготовил(а): "
                if c.language == "ru"
                else "Tayyorladi: "
            )
            details.append(label + student)

        if group:
            details.append("Guruh: " + group)

        if teacher:
            details.append("Tekshirdi: " + teacher)

        if details:
            draw_text(
                details,
                125, 165,
                700, 90,
                15,
                regular,
                theme.text,
                min_size=11,
                leading_factor=1.25,
            )



        pdf.setFillColor(color(theme.accent))
        pdf.setFont(bold, 10)
        pdf.drawString(
            125, 58, "SMARTSTUDENT"
        )


    def content_slide(item, number):
        background()

        draw_text(
            item.title,
            65, 475,
            820, 75,
            30,
            bold,
            theme.title,
            leading_factor=1.25,
            min_size=19,
        )

        rectangle(
            68, 425, 85, 5,
            theme.accent,
            radius=2,
        )

        rectangle(
            60, 105, 840, 295,
            theme.card,
            radius=16,
        )

        bullets = item.bullets or [""]

        bullet_lines = [
            "•  " + str(bullet)
            for bullet in bullets
        ]

        draw_text(
            bullet_lines,
            90, 365,
            780, 235,
            21,
            regular,
            theme.text,
            leading_factor=1.4,
            min_size=14,
            gap=10,
        )

        if item.fact:
            draw_text(
                "MUHIM FAKT: " + item.fact,
                70, 82,
                810, 35,
                13,
                bold,
                theme.accent,
                leading_factor=1.3,
                min_size=10,
            )

        footer(number)

    for index, item in enumerate(all_slides(c)):
        if index == 0:
            cover_slide(item)
        else:
            content_slide(item, index + 1)

        pdf.showPage()

    pdf.save()

    return path
