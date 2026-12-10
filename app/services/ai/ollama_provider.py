
from __future__ import annotations

import asyncio
import json
import re
import urllib.request
from urllib.error import HTTPError, URLError

from .base import SlideRequest
from .openai_provider import OpenAIProvider


class OllamaClient:
    """Mahalliy Ollama serveri bilan ishlash."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:11434",
        model: str = "qwen2.5:3b",
        timeout: int = 300,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def _generate_sync(self, prompt: str) -> str:
        payload = json.dumps(
            {
                "model": self.model,
                "prompt": prompt,
                "format": "json",
                "stream": False,
                "keep_alive": 0,
                "options": {
                    "temperature": 0.2,
                },
            },
            ensure_ascii=False,
        ).encode("utf-8")

        request = urllib.request.Request(
            url=f"{self.base_url}/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urllib.request.urlopen(
                request,
                timeout=self.timeout,
            ) as response:
                result = json.load(response)

        except (HTTPError, URLError, TimeoutError) as exc:
            raise RuntimeError(
                f"Ollama bilan bog'lanishda xatolik: {exc}"
            ) from exc

        answer = result.get("response", "").strip()

        if not answer:
            raise RuntimeError("Ollama bo'sh javob qaytardi.")

        return answer

    async def generate(self, prompt: str) -> str:
        return await asyncio.to_thread(
            self._generate_sync,
            prompt,
        )


class OllamaProvider(OpenAIProvider):
    """SmartStudent uchun mahalliy AI provayderi."""

    name = "ollama"
    is_demo = False

    def __init__(
        self,
        base_url: str,
        model: str,
        timeout: int = 300,
    ):
        # OpenAI constructorini chaqirmaymiz.
        self.client = OllamaClient(
            base_url=base_url,
            model=model,
            timeout=timeout,
        )

    @staticmethod
    def _requested_language(prompt: str) -> str:
        match = re.search(
            r"(?im)^\s*TIL:\s*(.+)$",
            prompt,
        )

        if match:
            value = match.group(1).strip().lower()

            if "rus" in value or "рус" in value:
                return "ru"

            if "o'zbek" in value or "uzbek" in value:
                return "uz"

        return ""

    async def _json(self, prompt: str) -> dict:
        """JSON javobni tekshirish va xatoda qayta so'rash."""

        language = self._requested_language(prompt)

        if language == "ru":
            instruction = (
                "Все текстовые значения JSON должны быть "
                "на русском языке. Не используй английский "
                "язык в заголовках, пунктах и заключении. "
                "Ключи JSON оставь без изменений."
            )
        elif language == "uz":
            instruction = (
                "Barcha JSON matn qiymatlarini faqat "
                "o'zbek tilida, lotin alifbosida yoz. "
                "Sarlavhalar va tushuntirishlarni ingliz "
                "tilida yozma. JSON kalitlarini o'zgartirma."
            )
        else:
            instruction = (
                "Follow the requested output language. "
                "Keep JSON keys unchanged."
            )

        full_prompt = (
            instruction
            + "\n\n"
            + prompt
            + "\n\nReturn only a valid JSON object."
        )

        last_error = None

        for attempt in range(2):
            raw = await self.client.generate(full_prompt)

            try:
                data = json.loads(raw)

                if not isinstance(data, dict):
                    raise ValueError(
                        "Ollama JSON obyekt qaytarmadi."
                    )

                return data

            except (json.JSONDecodeError, ValueError) as exc:
                last_error = exc

                full_prompt += (
                    "\n\nYour previous answer was invalid. "
                    "Return a valid JSON object only."
                )

        raise ValueError(
            f"Ollama JSON javobi noto'g'ri: {last_error}"
        )

    def _slide_prompt(self, req: SlideRequest) -> str:
        """Ollama uchun qisqa taqdimot so'rovi."""

        if req.slide_count not in (5, 10, 15, 20):
            raise ValueError(
                "Slaydlar soni 5, 10, 15 yoki 20 bo'lishi kerak."
            )

        main_count = req.slide_count - 2

        if req.language == "ru":
            instruction = """
Создай учебную презентацию на русском языке.

Все заголовки, пункты, факты и заключение
должны быть написаны строго на русском языке.

Каждый пункт должен быть полным,
содержательным предложением.

Не используй английский язык в текстовых
значениях JSON.
"""
        elif req.language == "uz":
            instruction = """
O'zbek tilida, lotin alifbosida taqdimot yarat.

Barcha sarlavhalar, tushuntirishlar,
faktlar va xulosalar o'zbek tilida bo'lsin.

Har bir punkt to'liq va mazmunli gap bo'lsin.

Matnlarni ingliz tilida yozma.
"""
        else:
            raise ValueError(
                "Faqat uz va ru tillari qo'llab-quvvatlanadi."
            )

        return f"""
{instruction}

FAN / SUBJECT: {req.subject}
MAVZU / TOPIC: {req.topic}

TOTAL SLIDES: {req.slide_count}
MAIN CONTENT SLIDES: {main_count}

IMPORTANT:
The title slide is created by the application.
The conclusion is a separate JSON object.

Return EXACTLY {main_count} items in "slides".
Do not put title or conclusion inside "slides".

Every main slide must contain:
- title: meaningful title
- bullets: exactly 3 informative sentences
- fact: reliable fact or empty string
- visual_hint: suitable illustration suggestion

Return JSON with this structure:

{{
  "slides": [
    {{
      "title": "Title",
      "bullets": [
        "First informative sentence.",
        "Second informative sentence.",
        "Third informative sentence."
      ],
      "fact": "",
      "visual_hint": ""
    }}
  ],
  "conclusion": {{
    "title": "Conclusion",
    "bullets": [
      "First conclusion.",
      "Second conclusion.",
      "Third conclusion."
    ]
  }}
}}

JSON keys must remain in English.
All text values must use the requested language.
Return only JSON.
"""

    async def generate_presentation(self, req: SlideRequest):
        """
        Ollama orqali slayd mazmunini yaratish.

        OpenAIProvider tekshiruvlari va natija
        tuzilishidan foydalanamiz.
        """

        # OpenAIProvider ichidagi mavjud tekshiruvlar
        # ishlashi uchun qisqa promptni _json orqali
        # uzatadigan vaqtinchalik usuldan foydalanmaymiz.
        #
        # Buning o'rniga Ollama natijasini tekshirib,
        # Slide va PresentationContent yaratamiz.

        from .base import Slide, PresentationContent

        main_count = req.slide_count - 2
        last_error = None

        for attempt in range(3):
            prompt = self._slide_prompt(req)

            if attempt > 0:
                prompt += (
                    "\n\nIMPORTANT: Your previous output "
                    "did not follow the required structure. "
                    f"Return EXACTLY {main_count} main slides. "
                    "Keep the requested language."
                )

            try:
                raw = await self.client.generate(prompt)
                data = json.loads(raw)

                if not isinstance(data, dict):
                    raise ValueError(
                        "JSON obyekt bo'lishi kerak."
                    )

                slides_data = data.get("slides")
                conclusion_data = data.get("conclusion")

                if not isinstance(slides_data, list):
                    raise ValueError(
                        "Slaydlar ro'yxati noto'g'ri."
                    )

                if len(slides_data) != main_count:
                    raise ValueError(
                        f"{main_count} ta asosiy slayd "
                        f"o'rniga {len(slides_data)} ta yaratildi."
                    )

                if not isinstance(conclusion_data, dict):
                    raise ValueError(
                        "Xulosa noto'g'ri formatda."
                    )

                slides = []

                for item in slides_data:
                    if not isinstance(item, dict):
                        raise ValueError(
                            "Slayd formati noto'g'ri."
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
                                minimum=3,
                                maximum=5,
                            ),
                            fact=str(
                                item.get("fact") or ""
                            ).strip(),
                            visual_hint=str(
                                item.get("visual_hint") or ""
                            ).strip(),
                        )
                    )

                conclusion = Slide(
                    title=self._text(
                        conclusion_data.get("title"),
                        "conclusion.title",
                    ),
                    bullets=self._string_list(
                        conclusion_data.get("bullets"),
                        "conclusion.bullets",
                        minimum=2,
                        maximum=5,
                    ),
                )

                return PresentationContent(
                    topic=req.topic,
                    subject=req.subject,
                    slides=slides,
                    conclusion=conclusion,
                    provider=self.name,
                    is_demo=False,
                    language=req.language,
                    university=req.university,
                    faculty=req.faculty,
                    department=req.department,
                    student=req.student,
                    group=req.group,
                    teacher=req.teacher,
                )

            except (ValueError, TypeError, KeyError) as exc:
                last_error = exc

        raise ValueError(
            "Ollama taqdimotni talabga mos "
            f"yarata olmadi: {last_error}"
        )

    async def generate_essay(self, req):
        """
        Mustaqil ish yaratish.

        Hozircha OpenAIProvider ichidagi mavjud
        tuzilma va tekshiruvlardan foydalanadi.
        """

        result = await super().generate_essay(req)

        result.provider = self.name
        result.is_demo = False

        return result
