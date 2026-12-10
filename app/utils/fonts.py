
from __future__ import annotations

import logging
from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

log = logging.getLogger(__name__)

_CANDIDATES = [
    (
        Path("C:/Windows/Fonts/times.ttf"),
        Path("C:/Windows/Fonts/timesbd.ttf"),
    ),
    (
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/arialbd.ttf"),
    ),
    (
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ),
]

REGULAR_NAME = "SS-Regular"
BOLD_NAME = "SS-Bold"


def register_fonts() -> tuple[str, str]:
    """PDF uchun Unicode shriftlarni xavfsiz ro'yxatdan o'tkazadi."""

    registered = set(pdfmetrics.getRegisteredFontNames())

    if REGULAR_NAME in registered and BOLD_NAME in registered:
        return REGULAR_NAME, BOLD_NAME

    for regular_path, bold_path in _CANDIDATES:
        if not regular_path.is_file() or not bold_path.is_file():
            continue

        try:
            if REGULAR_NAME not in registered:
                pdfmetrics.registerFont(
                    TTFont(REGULAR_NAME, str(regular_path))
                )

            if BOLD_NAME not in registered:
                pdfmetrics.registerFont(
                    TTFont(BOLD_NAME, str(bold_path))
                )

            log.info(
                "PDF shriftlari tanlandi: %s",
                regular_path.parent,
            )

            return REGULAR_NAME, BOLD_NAME

        except Exception:
            log.exception(
                "Shriftni yuklashda xatolik: %s",
                regular_path,
            )

    raise RuntimeError(
        "Unicode shrift topilmadi. "
        "Times New Roman, Arial yoki DejaVu Sans o'rnatilganini tekshiring."
    )
