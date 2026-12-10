
import asyncio

from app.services.ai.base import (
    EssayContent,
    EssayRequest,
    PresentationContent,
    SlideRequest,
)
from app.services.ai.factory import ResilientProvider
from app.services.ai.mock import MockAIProvider


class BrokenProvider:
    """Xatolik qaytaruvchi test provayderi."""

    name = "openai"
    is_demo = False

    async def generate_essay(self, req):
        raise RuntimeError("OpenAI test xatosi")

    async def generate_presentation(self, req):
        raise RuntimeError("OpenAI test xatosi")


class WorkingProvider:
    """Muvaffaqiyatli ishlaydigan test provayderi."""

    name = "openai"
    is_demo = False

    async def generate_essay(self, req):
        return EssayContent(
            topic=req.topic,
            subject=req.subject,
            introduction=["Haqiqiy AI kirish matni"],
            chapters=[],
            conclusion=["Haqiqiy AI xulosasi"],
            references=[],
            provider="openai",
            is_demo=False,
            language=req.language,
        )

    async def generate_presentation(self, req):
        return PresentationContent(
            topic=req.topic,
            subject=req.subject,
            slides=[
                # Test uchun bitta asosiy slayd
            ],
            conclusion=None,
            provider="openai",
            is_demo=False,
            language=req.language,
        )


def test_essay_fallback_to_mock():
    """OpenAI xato bersa mustaqil ish Mock orqali yaratiladi."""

    provider = ResilientProvider(
        BrokenProvider(),
        MockAIProvider(),
    )

    result = asyncio.run(
        provider.generate_essay(
            EssayRequest(
                subject="Informatika",
                topic="Sun'iy intellekt",
                pages=5,
                language="uz",
            )
        )
    )

    assert result.provider == "mock"
    assert result.is_demo is True
    assert len(result.chapters) > 0
    assert len(result.introduction) > 0


def test_presentation_fallback_to_mock():
    """OpenAI xato bersa taqdimot Mock orqali yaratiladi."""

    provider = ResilientProvider(
        BrokenProvider(),
        MockAIProvider(),
    )

    result = asyncio.run(
        provider.generate_presentation(
            SlideRequest(
                subject="Informatika",
                topic="Sun'iy intellekt",
                slide_count=5,
                language="uz",
            )
        )
    )

    assert result.provider == "mock"
    assert result.is_demo is True
    assert len(result.slides) == 3
    assert result.conclusion is not None


def test_successful_essay_keeps_openai_provider():
    """OpenAI muvaffaqiyatli ishlasa Mock ishga tushmaydi."""

    provider = ResilientProvider(
        WorkingProvider(),
        MockAIProvider(),
    )

    result = asyncio.run(
        provider.generate_essay(
            EssayRequest(
                subject="Informatika",
                topic="Sun'iy intellekt",
                pages=5,
                language="uz",
            )
        )
    )

    assert result.provider == "openai"
    assert result.is_demo is False
    assert result.introduction[0] == "Haqiqiy AI kirish matni"


def test_successful_presentation_keeps_openai_provider():
    """OpenAI taqdimotni muvaffaqiyatli yaratsa natija saqlanadi."""

    provider = ResilientProvider(
        WorkingProvider(),
        MockAIProvider(),
    )

    result = asyncio.run(
        provider.generate_presentation(
            SlideRequest(
                subject="Informatika",
                topic="Sun'iy intellekt",
                slide_count=5,
                language="uz",
            )
        )
    )

    assert result.provider == "openai"
    assert result.is_demo is False
    assert result.topic == "Sun'iy intellekt"
