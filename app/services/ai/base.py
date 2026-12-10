
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


# ==========================================
# 1. MUSTAQIL ISH SO'ROVI
# ==========================================

@dataclass
class EssayRequest:
    subject: str
    topic: str
    pages: int = 10
    language: str = "uz"


# ==========================================
# 2. SLAYD YARATISH SO'ROVI
# ==========================================

@dataclass
class SlideRequest:
    subject: str
    topic: str

    # Titul va xulosa ham umumiy songa kiradi
    slide_count: int = 10
    language: str = "uz"

    # Titul slaydi uchun ixtiyoriy ma'lumotlar
    university: str = ""
    faculty: str = ""
    department: str = ""
    student: str = ""
    group: str = ""
    teacher: str = ""


# ==========================================
# 3. MUSTAQIL ISH BO'LIMLARI
# ==========================================

@dataclass
class Chapter:
    title: str

    paragraphs: list[str] = field(default_factory=list)

    subsections: list["Chapter"] = field(
        default_factory=list
    )


# ==========================================
# 4. FOYDALANILGAN ADABIYOTLAR
# ==========================================

@dataclass
class Reference:
    text: str

    # Manba tekshirilgan yoki tekshirilmagan
    verified: bool = False


# ==========================================
# 5. MUSTAQIL ISH NATIJASI
# ==========================================

@dataclass
class EssayContent:
    topic: str
    subject: str

    introduction: list[str]
    chapters: list[Chapter]
    conclusion: list[str]
    references: list[Reference]

    provider: str
    is_demo: bool

    language: str = "uz"


# ==========================================
# 6. BITTA SLAYD MODELI
# ==========================================

@dataclass
class Slide:
    title: str
    bullets: list[str]

    fact: str = ""
    visual_hint: str = ""


# ==========================================
# 7. TAYYOR TAQDIMOT MODELI
# ==========================================

@dataclass
class PresentationContent:
    topic: str
    subject: str

    # Titul va xulosadan tashqari slaydlar
    slides: list[Slide]

    conclusion: Slide

    provider: str
    is_demo: bool

    language: str = "uz"

    # Titul slaydi uchun ma'lumotlar
    university: str = ""
    faculty: str = ""
    department: str = ""
    student: str = ""
    group: str = ""
    teacher: str = ""


# ==========================================
# 8. SUN'IY INTELLEKT PROVAYDERI
# ==========================================

class AIProvider(ABC):

    name: str = "base"
    is_demo: bool = False

    @abstractmethod
    async def generate_essay(
        self,
        req: EssayRequest,
    ) -> EssayContent:
        ...

    @abstractmethod
    async def generate_presentation(
        self,
        req: SlideRequest,
    ) -> PresentationContent:
        ...
