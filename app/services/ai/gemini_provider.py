
from __future__ import annotations

import json
import logging

from google import genai
from google.genai import types

from .openai_provider import OpenAIProvider

log = logging.getLogger(__name__)


class GeminiProvider(OpenAIProvider):
    name = "gemini"
    is_demo = False

    def __init__(self, api_key: str, model: str):
        if not api_key or not api_key.strip():
            raise ValueError("Gemini API kaliti ko'rsatilmagan.")

        self._client = genai.Client(api_key=api_key)
        self._model = model

    async def check_health(self) -> bool:
        try:
            response = await self._client.aio.models.generate_content(
                model=self._model,
                contents="Faqat OK deb javob ber.",
                config=types.GenerateContentConfig(
                    max_output_tokens=16,
                    temperature=0,
                ),
            )
            return bool(response.text and response.text.strip())
        except Exception:
            log.exception("Gemini API tekshiruvida xatolik.")
            return False

    async def _json(self, prompt: str) -> dict:
        response = await self._client.aio.models.generate_content(
            model=self._model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=(
                    "Sen SmartStudent uchun akademik material "
                    "tayyorlovchi yordamchisan. "
                    "Faqat JSON formatida javob ber. "
                    "Foydalanuvchi tilida yoz. "
                    "Mavzuga aloqasiz matn yozma. "
                    "Bir xil paragrafni takrorlama. "
                    "Mavjud bo'lmagan fakt yoki manbani "
                    "haqiqiy deb ko'rsatma."
                ),
                response_mime_type="application/json",
                temperature=0.4,
            ),
        )

        if not response.text:
            raise ValueError("Gemini bo'sh javob qaytardi.")

        data = json.loads(response.text)

        if not isinstance(data, dict):
            raise ValueError("Gemini JSON obyekt qaytarishi kerak.")

        return data
