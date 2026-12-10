
from __future__ import annotations

import logging

from app.core.config import Settings, get_settings
from .base import (
    AIProvider,
    EssayContent,
    EssayRequest,
    PresentationContent,
    SlideRequest,
)
from .mock import MockAIProvider
from .monitor import AIMonitor

log = logging.getLogger(__name__)


class ResilientProvider(AIProvider):
    """Asosiy AI ishlamasa, zaxira AI'dan foydalanadi."""

    def __init__(
        self,
        primary: AIProvider,
        fallback: AIProvider,
        monitor: AIMonitor | None = None,
    ):
        self.primary = primary
        self.fallback = fallback
        self.monitor = monitor
        self.name = primary.name
        self.is_demo = False

    async def _primary_failed(self, error: Exception) -> None:
        if self.monitor is None:
            return
        try:
            await self.monitor.primary_failed(
                self.primary.name,
                self.fallback.name,
                error,
            )
        except Exception:
            log.exception("AI monitoring xatosi")

    async def _both_failed(
        self,
        primary_error: Exception,
        fallback_error: Exception,
    ) -> None:
        if self.monitor is None:
            return
        try:
            await self.monitor.both_failed(
                self.primary.name,
                self.fallback.name,
                primary_error,
                fallback_error,
            )
        except Exception:
            log.exception("AI monitoring xatosi")

    async def check_health(self) -> bool:
        for provider in (self.primary, self.fallback):
            if provider.is_demo:
                continue

            check = getattr(provider, "check_health", None)
            if not callable(check):
                continue

            try:
                if await check():
                    return True
            except Exception:
                log.exception(
                    "%s AI tekshiruvida xatolik",
                    provider.name,
                )

        return False

    async def generate_essay(
        self,
        req: EssayRequest,
    ) -> EssayContent:
        primary_error: Exception | None = None

        try:
            result = await self.primary.generate_essay(req)
            result.provider = self.primary.name
            result.is_demo = self.primary.is_demo
            return result

        except Exception as exc:
            primary_error = exc
            log.exception(
                "%s mustaqil ish yaratolmadi. "
                "%s ishga tushadi.",
                self.primary.name,
                self.fallback.name,
            )
            await self._primary_failed(exc)

        try:
            result = await self.fallback.generate_essay(req)
            result.provider = self.fallback.name
            result.is_demo = self.fallback.is_demo
            return result

        except Exception as exc:
            log.exception(
                "%s ham mustaqil ish yaratolmadi.",
                self.fallback.name,
            )
            await self._both_failed(primary_error, exc)
            raise

    async def generate_presentation(
        self,
        req: SlideRequest,
    ) -> PresentationContent:
        primary_error: Exception | None = None

        try:
            result = await self.primary.generate_presentation(req)
            result.provider = self.primary.name
            result.is_demo = self.primary.is_demo
            return result

        except Exception as exc:
            primary_error = exc
            log.exception(
                "%s slayd yaratolmadi. "
                "%s ishga tushadi.",
                self.primary.name,
                self.fallback.name,
            )
            await self._primary_failed(exc)

        try:
            result = await self.fallback.generate_presentation(req)
            result.provider = self.fallback.name
            result.is_demo = self.fallback.is_demo
            return result

        except Exception as exc:
            log.exception(
                "%s ham slayd yaratolmadi.",
                self.fallback.name,
            )
            await self._both_failed(primary_error, exc)
            raise


class MonitoredProvider(AIProvider):
    """Faqat bitta AI sozlanganida xatolarni kuzatadi."""

    def __init__(
        self,
        provider: AIProvider,
        monitor: AIMonitor,
    ):
        self.provider = provider
        self.monitor = monitor
        self.name = provider.name
        self.is_demo = provider.is_demo

    async def check_health(self) -> bool:
        return await self.provider.check_health()

    async def generate_essay(
        self,
        req: EssayRequest,
    ) -> EssayContent:
        try:
            return await self.provider.generate_essay(req)
        except Exception as exc:
            try:
                await self.monitor.send_alert(
                    f"single:{self.name}",
                    f"⚠️ SmartStudent — {self.name} AI xatosi\n"
                    f"Xato turi: {type(exc).__name__}\n"
                    "Generatsiya bajarilmadi.",
                )
            except Exception:
                log.exception("AI monitoring xatosi")
            raise

    async def generate_presentation(
        self,
        req: SlideRequest,
    ) -> PresentationContent:
        try:
            return await self.provider.generate_presentation(req)
        except Exception as exc:
            try:
                await self.monitor.send_alert(
                    f"single:{self.name}",
                    f"⚠️ SmartStudent — {self.name} AI xatosi\n"
                    f"Xato turi: {type(exc).__name__}\n"
                    "Generatsiya bajarilmadi.",
                )
            except Exception:
                log.exception("AI monitoring xatosi")
            raise


def get_ai_provider(
    settings: Settings | None = None,
    monitor: AIMonitor | None = None,
) -> AIProvider:
    s = settings or get_settings()
    mode = s.ai_provider.lower().strip()

    if mode == "mock":
        return MockAIProvider()

    providers: list[AIProvider] = []

    if s.openai_api_key:
        try:
            from .openai_provider import OpenAIProvider
            providers.append(
                OpenAIProvider(s.openai_api_key, s.openai_model)
            )
        except Exception:
            log.exception("OpenAI provayderini yaratib bo'lmadi.")

    if s.gemini_api_key:
        try:
            from .gemini_provider import GeminiProvider
            providers.append(
                GeminiProvider(s.gemini_api_key, s.gemini_model)
            )
        except Exception:
            log.exception("Gemini provayderini yaratib bo'lmadi.")

    if not providers:
        raise RuntimeError(
            "Haqiqiy AI mavjud emas. "
            "OpenAI yoki Gemini API kalitini sozlang."
        )

    if len(providers) == 1:
        if monitor is not None:
            return MonitoredProvider(providers[0], monitor)
        return providers[0]

    return ResilientProvider(
        primary=providers[0],
        fallback=providers[1],
        monitor=monitor,
    )
