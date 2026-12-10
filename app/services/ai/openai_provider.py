
from __future__ import annotations

import json
import logging
from typing import Any

from .base import (
    AIProvider,
    Chapter,
    EssayContent,
    EssayRequest,
    PresentationContent,
    Reference,
    Slide,
    SlideRequest,
)

log = logging.getLogger(__name__)

_LANG = {
    "uz": "o'zbek",
    "ru": "rus",
}


class OpenAIProvider(AIProvider):
    name = "openai"
    is_demo = False

    def __init__(self, api_key: str, model: str):
        if not api_key or not api_key.strip():
            raise ValueError("OpenAI API kaliti ko'rsatilmagan.")

        from openai import AsyncOpenAI

        self._client = AsyncOpenAI(
            api_key=api_key,
            timeout=180.0,
            max_retries=2,
        )
        self._model = model

    async def check_health(self) -> bool:
        """
        OpenAI API tayyorligini kichik so'rov bilan tekshiradi.
        To'liq hujjat yaratmaydi.
        """
        try:
            response = await self._client.with_options(
                timeout=15.0,
                max_retries=0,
            ).chat.completions.create(
                model=self._model,
                messages=[
                    {
                        "role": "user",
                        "content": "Faqat OK deb javob ber.",
                    }
                ],
                max_completion_tokens=8,
            )

            if not response.choices:
                return False

            content = response.choices[0].message.content

            return bool(content and content.strip())

        except Exception:
            log.exception(
                "OpenAI API tayyorligini tekshirishda xatolik."
            )
            return False

    # ------------------------------------------
    # UMUMIY YORDAMCHI FUNKSIYALAR
    # ------------------------------------------

    @staticmethod
    def _text(value: Any, field: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                f"AI javobida '{field}' matni mavjud emas yoki noto'g'ri."
            )

        return value.strip()

    @staticmethod
    def _string_list(
        value: Any,
        field: str,
        *,
        minimum: int = 1,
        maximum: int = 100,
    ) -> list[str]:

        if not isinstance(value, list):
            raise ValueError(
                f"'{field}' ro'yxat ko'rinishida bo'lishi kerak."
            )

        if not minimum <= len(value) <= maximum:
            raise ValueError(
                f"'{field}' elementlari soni noto'g'ri: {len(value)}."
            )

        result = []

        for index, item in enumerate(value):
            result.append(
                OpenAIProvider._text(
                    item,
                    f"{field}[{index}]",
                )
            )

        return result

    async def _json(self, prompt: str) -> dict:
        response = await self._client.chat.completions.create(
            model=self._model,
            response_format={"type": "json_object"},
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Sen SmartStudent uchun akademik material "
                        "tayyorlovchi yordamchisan. "
                        "Faqat to'g'ri JSON formatida javob ber. "
                        "Foydalanuvchi tilida yoz. "
                        "Mavzuga aloqasiz umumiy matn yozma. "
                        "Bir xil paragrafni takrorlama. "
                        "Mavjud bo'lmagan fakt, statistika, tajriba, "
                        "kitob yoki maqolani haqiqiy deb ko'rsatma. "
                        "Manba ma'lumotlari aniq bo'lmasa, ularni "
                        "to'qib chiqarmagin. "
                        "Matn mantiqiy, tushunarli va izchil bo'lsin."
                    ),
                },
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
        )

        if not response.choices:
            raise ValueError("AI bo'sh javob qaytardi.")

        content = response.choices[0].message.content

        if not content:
            raise ValueError("AI javobida JSON mavjud emas.")

        try:
            data = json.loads(content)
        except json.JSONDecodeError as exc:
            raise ValueError(
                "AI noto'g'ri JSON formatida javob qaytardi."
            ) from exc

        if not isinstance(data, dict):
            raise ValueError("AI javobi JSON obyekt bo'lishi kerak.")

        return data

    # ------------------------------------------
    # BOBLARNI TEKSHIRISH VA O'GIRISH
    # ------------------------------------------

    @classmethod
    def _chapter(
        cls,
        data: Any,
        depth: int = 1,
    ) -> Chapter:

        if depth > 3:
            raise ValueError(
                "Boblarning ichki darajasi ruxsat etilgan chegaradan oshdi."
            )

        if not isinstance(data, dict):
            raise ValueError("Bob noto'g'ri formatda.")

        title = cls._text(
            data.get("title"),
            "chapter.title",
        )

        paragraphs = data.get("paragraphs", [])

        if not isinstance(paragraphs, list):
            raise ValueError("Bob paragraflari ro'yxat bo'lishi kerak.")

        if len(paragraphs) > 50:
            raise ValueError("Bobda paragraflar soni juda ko'p.")

        clean_paragraphs = [
            cls._text(item, "chapter.paragraph")
            for item in paragraphs
        ]

        subsections_data = data.get("subsections", [])

        if not isinstance(subsections_data, list):
            raise ValueError(
                "Kichik bo'limlar ro'yxat ko'rinishida bo'lishi kerak."
            )

        if len(subsections_data) > 15:
            raise ValueError("Kichik bo'limlar soni juda ko'p.")

        subsections = [
            cls._chapter(item, depth + 1)
            for item in subsections_data
        ]

        if not clean_paragraphs and not subsections:
            raise ValueError(
                f"'{title}' bo'limida mazmun mavjud emas."
            )

        return Chapter(
            title=title,
            paragraphs=clean_paragraphs,
            subsections=subsections,
        )

    # ------------------------------------------
    # MUSTAQIL ISH GENERATORI
    # ------------------------------------------

    async def generate_essay(
        self,
        req: EssayRequest,
    ) -> EssayContent:

        language = _LANG.get(req.language, "o'zbek")

        pages = max(3, min(30, int(req.pages)))

        prompt = f"""
SmartStudent platformasi uchun akademik mustaqil ish tayyorla.

TIL: {language}
FAN: {req.subject}
MAVZU: {req.topic}
SO'RALGAN HAJM: taxminan {pages} bet.

ASOSIY TALABLAR:

1. Matn ilmiy-akademik uslubda yozilsin.
2. Mavzu to'liq ochib berilsin.
3. Kirish qismi 4-6 ta mazmunli paragrafdan iborat bo'lsin.
4. Kirishda quyidagilar yoritilsin:
   - mavzuning dolzarbligi;
   - ishning maqsadi;
   - ishning vazifalari;
   - tadqiqot obyekti;
   - tadqiqot predmeti;
   - amaliy ahamiyati.
5. Asosiy qism 3-5 ta bobdan tashkil topishi kerak.
6. Har bir bobda 2-3 ta kichik bo'lim bo'lsin.
7. Har bir kichik bo'limda 3-5 ta mazmunli paragraf bo'lsin.
8. Paragraflar bir-birini takrorlamasin.
9. Nazariy tushunchalar, tahlil, amaliy misollar va
   mavzuga tegishli xulosalar ishlatilsin.
10. Texnik mavzularda mos bo'lsa, formulalar, o'lchov
    birliklari, texnik parametrlar va hisoblash misollari
    keltirilsin. Ishonchsiz raqamlarni to'qib yozma.
11. Xulosa 3-5 ta mazmunli paragrafdan iborat bo'lsin.
12. Foydalanilgan adabiyotlarda faqat mavjudligi va
    bibliografik ma'lumotlari aniq bo'lgan manbalarni keltir.
    Ishonching bo'lmasa, ro'yxatni bo'sh qaytar.
13. Matnni sahifani to'ldirish uchun sun'iy takrorlama.
14. Mavzuga aloqasiz umumiy gaplardan qoch.

JAVOB FAQAT QUYIDAGI JSON TUZILISHIDA BO'LSIN:

{{
  "introduction": [
    "Kirish paragrafi"
  ],
  "chapters": [
    {{
      "title": "1-bob. Bob nomi",
      "paragraphs": [],
      "subsections": [
        {{
          "title": "1.1. Kichik bo'lim",
          "paragraphs": [
            "Batafsil mazmunli paragraf",
            "Yana bir tahliliy paragraf"
          ],
          "subsections": []
        }}
      ]
    }}
  ],
  "conclusion": [
    "Xulosa paragrafi"
  ],
  "references": [
    "Muallif. Kitob nomi. Nashriyot, yil."
  ]
}}

Faqat JSON qaytar. Markdown ishlatma.
"""

        data = await self._json(prompt)

        introduction = self._string_list(
            data.get("introduction"),
            "introduction",
            minimum=2,
            maximum=15,
        )

        chapters_data = data.get("chapters")

        if not isinstance(chapters_data, list):
            raise ValueError("Boblar ro'yxati noto'g'ri.")

        if not 2 <= len(chapters_data) <= 7:
            raise ValueError("Boblar soni talabga mos emas.")

        chapters = [
            self._chapter(chapter)
            for chapter in chapters_data
        ]

        conclusion = self._string_list(
            data.get("conclusion"),
            "conclusion",
            minimum=2,
            maximum=15,
        )

        raw_references = data.get("references", [])

        if not isinstance(raw_references, list):
            raise ValueError("Adabiyotlar ro'yxati noto'g'ri.")

        if len(raw_references) > 30:
            raise ValueError("Adabiyotlar soni juda ko'p.")

        references = [
            Reference(
                text=self._text(item, "reference"),
                verified=False,
            )
            for item in raw_references
        ]

        return EssayContent(
            topic=req.topic,
            subject=req.subject,
            introduction=introduction,
            chapters=chapters,
            conclusion=conclusion,
            references=references,
            provider=self.name,
            is_demo=False,
            language=req.language,
        )

    # ------------------------------------------
    # TAQDIMOT GENERATORI
    # ------------------------------------------

    async def generate_presentation(
        self,
        req: SlideRequest,
    ) -> PresentationContent:

        language = _LANG.get(req.language, "o'zbek")

        if not 2 <= req.slide_count <= 30:
            raise ValueError(
                "Slaydlar soni 2 dan 30 tagacha bo'lishi kerak."
            )

        content_count = req.slide_count - 2

        prompt = f"""
SmartStudent uchun professional taqdimot mazmunini yarat.

TIL: {language}
FAN: {req.subject}
MAVZU: {req.topic}

JAMI SLAYDLAR: {req.slide_count}
TITUL VA XULOSA SLAYDLARI BILAN BIRGA.

ASOSIY TALABLAR:

1. Faqat mavzuga tegishli mazmun yoz.
2. Asosiy slaydlar soni aynan {content_count} ta bo'lsin.
3. Har bir slaydning sarlavhasi alohida bo'lsin.
4. Har bir slaydda 3-5 ta qisqa, mazmunli punkt bo'lsin.
5. Slaydlar ketma-ketligi mantiqiy bo'lsin.
6. Mavzuga mos misollar va tushuntirishlar keltir.
7. Statistik faktlarni o'ylab topma.
8. Vizual tavsiyalar ber: sxema, diagramma, jadval yoki rasm.
9. Yakuniy slayd xulosa bo'lsin.
10. Matn slaydga sig'adigan darajada ixcham bo'lsin.

JSON FORMAT:

{{
  "slides": [
    {{
      "title": "Slayd sarlavhasi",
      "bullets": [
        "Birinchi fikr",
        "Ikkinchi fikr",
        "Uchinchi fikr"
      ],
      "fact": "Mavzuga oid ishonchli fakt yoki bo'sh satr",
      "visual_hint": "Mos vizual material tavsiyasi"
    }}
  ],
  "conclusion": {{
    "title": "Xulosa",
    "bullets": [
      "Birinchi xulosa",
      "Ikkinchi xulosa",
      "Uchinchi xulosa"
    ]
  }}
}}

Faqat JSON qaytar.
"""


        # AI javobini tekshirish va kerak bo'lsa qayta yaratish.
        # Hozircha JSON olishdagi xatolar uchun qayta urinish.
        last_error = None

        for attempt in range(2):
            try:
                data = await self._json(prompt)
                break
            except (ValueError, json.JSONDecodeError) as exc:
                last_error = exc

                if attempt == 1:
                    raise

                log.warning(
                    "AI JSON javobida xatolik. Qayta urinish: %s",
                    exc,
                )
        else:
            raise RuntimeError(
                "AI javobini olishning imkoni bo'lmadi."
            ) from last_error


        slides_data = data.get("slides")

        if not isinstance(slides_data, list):
            raise ValueError("Slaydlar ro'yxati noto'g'ri.")

        if len(slides_data) != content_count:
            raise ValueError(
                f"AI {content_count} ta asosiy slayd o'rniga "
                f"{len(slides_data)} ta slayd qaytardi."
            )

        slides = []

        for index, item in enumerate(slides_data):
            if not isinstance(item, dict):
                raise ValueError(
                    f"{index + 1}-slayd noto'g'ri formatda."
                )

            slides.append(
                Slide(
                    title=self._text(
                        item.get("title"),
                        "slide.title",
                    ),
                    bullets=self._string_list(
                        item.get("bullets"),
                        "slide.bullets",
                        minimum=2,
                        maximum=8,
                    ),
                    fact=(
                        item.get("fact", "")
                        if isinstance(item.get("fact", ""), str)
                        else ""
                    ),
                    visual_hint=(
                        item.get("visual_hint", "")
                        if isinstance(item.get("visual_hint", ""), str)
                        else ""
                    ),
                )
            )

        conclusion_data = data.get("conclusion")

        if not isinstance(conclusion_data, dict):
            raise ValueError("Xulosa slaydi noto'g'ri.")

        conclusion = Slide(
            title=self._text(
                conclusion_data.get("title"),
                "conclusion.title",
            ),
            bullets=self._string_list(
                conclusion_data.get("bullets"),
                "conclusion.bullets",
                minimum=2,
                maximum=8,
            ),
        )

        # Takroriy sarlavha va matnlarni tekshirish.
        def normalize(text: str) -> str:
            return " ".join(text.casefold().split())

        seen_titles = set()
        seen_bullets = set()

        for index, slide in enumerate([*slides, conclusion], start=2):
            title_key = normalize(slide.title)

            if title_key in seen_titles:
                raise ValueError(
                    f"{index}-slaydda takroriy sarlavha: "
                    f"{slide.title}"
                )

            seen_titles.add(title_key)

            for bullet in slide.bullets:
                bullet_key = normalize(bullet)

                if bullet_key in seen_bullets:
                    raise ValueError(
                        f"{index}-slaydda takroriy matn: "
                        f"{bullet}"
                    )

                seen_bullets.add(bullet_key)


        return PresentationContent(
            topic=req.topic,
            subject=req.subject,
            slides=slides,
            conclusion=conclusion,
            provider=self.name,
            is_demo=False,
            language=req.language,
        )
