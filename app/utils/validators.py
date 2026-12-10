import re

_CTRL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def clean_text(value: str | None, min_len: int = 2, max_len: int = 200) -> str | None:
    """Foydalanuvchi matnini tozalaydi; yaroqsiz bo'lsa None qaytaradi."""
    if not value:
        return None
    v = " ".join(_CTRL.sub("", value).split())
    return v if min_len <= len(v) <= max_len else None


def parse_pages(value: str | None, lo: int = 3, hi: int = 30) -> int | None:
    v = (value or "").strip()
    return int(v) if v.isdigit() and lo <= int(v) <= hi else None
