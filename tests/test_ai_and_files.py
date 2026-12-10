import asyncio
from docx import Document
from pptx import Presentation
import pytest
from app.core.config import Settings
from app.services.ai.base import AIProvider, EssayRequest, SlideRequest
from app.services.ai.factory import ResilientProvider, get_ai_provider
from app.services.ai.mock import DEMO_NOTICE, MockAIProvider
from app.services.documents.docx_builder import build_docx
from app.services.documents.pdf_builder import build_pdf
from app.services.presentations.pdf_slides import build_slides_pdf
from app.services.presentations.pptx_builder import build_pptx

run = asyncio.run


def test_no_key_raises_error():
    settings = Settings(
        ai_provider="openai",
        openai_api_key="",
        gemini_api_key="",
        _env_file=None,
    )

    with pytest.raises(RuntimeError, match="Haqiqiy AI mavjud emas"):
        get_ai_provider(settings)


def test_mock_mode_is_explicit():
    settings = Settings(
        ai_provider="mock",
        openai_api_key="",
        gemini_api_key="",
        _env_file=None,
    )

    provider = get_ai_provider(settings)

    assert isinstance(provider, MockAIProvider)
    assert provider.is_demo is True

@pytest.mark.parametrize("lang", ["uz", "ru"])
def test_docx_and_pdf(tmp_path, lang):
    c = run(MockAIProvider().generate_essay(EssayRequest("Fizika", "Kvant mexanikasi", 12, lang)))
    assert c.is_demo and all(not r.verified for r in c.references)
    d = build_docx(c, tmp_path / "a.docx", student="Ali Valiyev", group="166-23")
    text = "\n".join(p.text for p in Document(d).paragraphs)
    assert "Ali Valiyev" in text
    assert DEMO_NOTICE[lang] not in text
    pdf = build_pdf(c, tmp_path / "a.pdf")
    assert pdf.read_bytes().startswith(b"%PDF") and pdf.stat().st_size > 2000


@pytest.mark.parametrize("n", [5, 10, 15, 20])
@pytest.mark.parametrize("design", ["minimal", "tech", "classic", "creative"])
def test_pptx_and_pdf(tmp_path, n, design):
    c = run(MockAIProvider().generate_presentation(SlideRequest("Informatika", "AI", n, "uz")))
    f = build_pptx(c, tmp_path / "s.pptx", design)
    assert len(Presentation(f).slides) == n
    assert build_slides_pdf(c, tmp_path / "s.pdf", design).read_bytes().startswith(b"%PDF")


class _Broken(AIProvider):
    name = "broken"
    async def generate_essay(self, req): raise RuntimeError("API down")
    async def generate_presentation(self, req): raise RuntimeError("API down")


def test_fallback_when_api_fails():
    r = ResilientProvider(_Broken(), MockAIProvider())
    c = run(r.generate_essay(EssayRequest("A", "B", 6)))
    assert c.is_demo and c.provider == "mock"
