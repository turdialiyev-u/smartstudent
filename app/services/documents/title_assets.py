from pathlib import Path

ASSETS = Path(__file__).resolve().parents[3] / "assets" / "universities"


def find_logo(university: str) -> Path | None:
    name = (university or "").strip().lower()

    is_tdtu = (
        name == "tdtu"
        or "toshkent davlat texnika universiteti" in name
        or "tashkent state technical university" in name
    )

    if is_tdtu:
        logo = ASSETS / "tdtu.png"
        if logo.is_file():
            return logo

    return None
