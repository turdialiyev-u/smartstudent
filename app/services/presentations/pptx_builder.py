
from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

from app.services.ai.base import PresentationContent, Slide
from .themes import THEMES


def rgb(value: str) -> RGBColor:
    return RGBColor.from_string(value)



def all_slides(c: PresentationContent) -> list[Slide]:
    """Titul, asosiy slaydlar va xulosani birlashtirish."""

    title = Slide(
        title=c.topic,
        bullets=[c.subject],
    )

    # Bitta slaydli taqdimot uchun
    # alohida titul va xulosa yaratmaymiz.
    if not c.slides and not c.conclusion.bullets:
        return [title]

    return [title, *c.slides, c.conclusion]



def build_pptx(
    c: PresentationContent,
    path: str | Path,
    design: str = "minimal",
) -> Path:

    th = THEMES.get(design, THEMES["minimal"])

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    blank = prs.slide_layouts[6]

    def add_shape(slide, shape, x, y, w, h, color):
        item = slide.shapes.add_shape(
            shape,
            Inches(x),
            Inches(y),
            Inches(w),
            Inches(h),
        )
        item.fill.solid()
        item.fill.fore_color.rgb = rgb(color)
        item.line.fill.background()
        return item

    def add_text(
        slide,
        x,
        y,
        w,
        h,
        content,
        size,
        color,
        *,
        bold=False,
        font=None,
        align=PP_ALIGN.LEFT,
        valign=MSO_ANCHOR.MIDDLE,
        margin=0.08,
    ):
        box = slide.shapes.add_textbox(
            Inches(x),
            Inches(y),
            Inches(w),
            Inches(h),
        )

        tf = box.text_frame
        tf.clear()
        tf.word_wrap = True
        tf.vertical_anchor = valign
        tf.margin_left = Inches(margin)
        tf.margin_right = Inches(margin)
        tf.margin_top = Inches(margin)
        tf.margin_bottom = Inches(margin)

        if isinstance(content, str):
            content = [content]

        for index, line in enumerate(content):
            p = tf.paragraphs[0] if index == 0 else tf.add_paragraph()
            p.text = str(line)
            p.alignment = align
            p.space_after = Pt(12)

            for run in p.runs:
                run.font.name = font or th.font
                run.font.size = Pt(size)
                run.font.bold = bold
                run.font.color.rgb = rgb(color)

        return box

    def add_background(slide):
        background = slide.background.fill
        background.solid()
        background.fore_color.rgb = rgb(th.bg)

    def add_footer(slide, number):
        add_shape(
            slide,
            MSO_SHAPE.RECTANGLE,
            0.65,
            7.08,
            12.0,
            0.025,
            th.secondary,
        )
        add_text(
            slide,
            11.9,
            7.1,
            0.7,
            0.25,
            str(number),
            10,
            th.secondary,
            align=PP_ALIGN.RIGHT,
        )

    def fit_size(lines, max_size, min_size=17):
        total = sum(len(str(line)) for line in lines)
        if total > 500:
            return min_size
        if total > 350:
            return max(min_size, max_size - 8)
        if total > 220:
            return max(min_size, max_size - 4)
        return max_size

    for index, item in enumerate(all_slides(c)):
        slide = prs.slides.add_slide(blank)
        add_background(slide)

        if index == 0:
            # TITUL SLAYDI
            add_shape(
                slide,
                MSO_SHAPE.RECTANGLE,
                0,
                0,
                0.25,
                7.5,
                th.accent,
            )

            add_shape(
                slide,
                MSO_SHAPE.ROUNDED_RECTANGLE,
                0.9,
                1.1,
                11.5,
                5.1,
                th.card,
            )

            add_shape(
                slide,
                MSO_SHAPE.RECTANGLE,
                1.35,
                2.0,
                0.12,
                2.7,
                th.accent,
            )

            title_size = fit_size([item.title], 40, 25)

            add_text(
                slide,
                1.75,
                1.75,
                9.8,
                2.2,
                item.title,
                title_size,
                th.title,
                bold=True,
            )

            add_text(
                slide,
                1.8,
                4.1,
                9.5,
                1.4,
                item.bullets,
                19,
                th.text,
            )
            # Tayyorlagan talabaning ism-familiyasi
            student = getattr(c, "student", "").strip()

            if student:
                label = (
                    "Подготовил(а): "
                    if c.language == "ru"
                    else "Tayyorladi: "
                )

                add_text(
                    slide,
                    1.8,
                    5.55,
                    9.5,
                    0.45,
                    label + student,
                    17,
                    th.text,
                )

            add_text(
                slide,
                1.8,
                6.45,
                9,
                0.35,
                "SMARTSTUDENT",
                11,
                th.accent,
                bold=True,
            )

        else:
            # KONTENT VA XULOSA SLAYDLARI
            add_shape(
                slide,
                MSO_SHAPE.RECTANGLE,
                0,
                0,
                0.22,
                7.5,
                th.accent,
            )

            add_text(
                slide,
                0.8,
                0.35,
                11.7,
                1.0,
                item.title,
                fit_size([item.title], 30, 21),
                th.title,
                bold=True,
            )

            add_shape(
                slide,
                MSO_SHAPE.RECTANGLE,
                0.85,
                1.42,
                1.1,
                0.07,
                th.accent,
            )

            bullets = item.bullets or [""]

            card_y = 1.8
            card_h = 3.9

            add_shape(
                slide,
                MSO_SHAPE.ROUNDED_RECTANGLE,
                0.8,
                card_y,
                11.7,
                card_h,
                th.card,
            )

            content_size = fit_size(bullets, 22, 16)

            add_text(
                slide,
                1.2,
                card_y + 0.3,
                10.9,
                card_h - 0.6,
                [f"•  {bullet}" for bullet in bullets],
                content_size,
                th.text,
            )

            if item.fact:
                add_text(
                    slide,
                    0.95,
                    5.85,
                    11.2,
                    0.75,
                    f"MUHIM FAKT: {item.fact}",
                    13,
                    th.accent,
                    bold=True,
                )

            add_footer(slide, index + 1)

        if item.visual_hint:
            slide.notes_slide.notes_text_frame.text = (
                "Vizual tavsiya:\n" + item.visual_hint
            )

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    prs.save(path)
    return path
