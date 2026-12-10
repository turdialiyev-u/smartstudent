
from dataclasses import dataclass


@dataclass(frozen=True)
class Theme:
    bg: str
    title: str
    text: str
    accent: str
    font: str
    secondary: str
    card: str


THEMES = {
    "minimal": Theme(
        bg="FFFFFF",
        title="17202A",
        text="344054",
        accent="16856B",
        font="Aptos",
        secondary="667085",
        card="F2F7F5",
    ),

    "tech": Theme(
        bg="0B1120",
        title="E0F2FE",
        text="CBD5E1",
        accent="38BDF8",
        font="Aptos",
        secondary="818CF8",
        card="17243A",
    ),

    "classic": Theme(
        bg="F8F4EA",
        title="4A2C20",
        text="38332E",
        accent="A8793A",
        font="Georgia",
        secondary="806C55",
        card="EEE5D5",
    ),

    "creative": Theme(
        bg="FFF7F0",
        title="9D174D",
        text="343A40",
        accent="F97316",
        font="Aptos Display",
        secondary="9333EA",
        card="FFE8D6",
    ),
}
