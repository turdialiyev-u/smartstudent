from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    bot_token: str = ""
    admin_id: int = 0
    database_url: str = "postgresql+asyncpg://user:password@localhost:5432/smartstudent"
    ai_provider: str = "mock"

    # Bulutli AI
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    # Google Gemini — zaxira haqiqiy AI
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    # Mahalliy AI (Ollama)
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:3b"
    ollama_timeout: int = 300
    free_limit: int = 1
    free_mode: bool = False  # True bo'lsa, barcha buyurtmalar vaqtincha bepul
    test_mode: bool = False
    premium_promo_code: str = "UMIDJOn"
    price_essay: int = 3000
    price_slides: int = 3500
    generated_dir: str = "generated"
    payment_provider: str = "mock"  # mock | click | payme (click/payme keyinchalik)
    # Qo'lda karta orqali to'lov
    manual_payment_enabled: bool = False
    manual_payment_card: str = ""
    manual_payment_card_holder: str = ""
    mock_payment_secret: str = ""  # bo'sh bo'lsa har ishga tushirishda tasodifiy
    auto_create_tables: bool = False  # faqat tezkor sinov uchun; asosiy yo'l: alembic upgrade head

    def price_for(self, kind: str, quantity: int | None = None) -> int:
        """Buyurtma hajmiga qarab narx. Eski chaqiruvlar uchun quantity ixtiyoriy."""
        if kind not in ("essay", "slides"):
            raise ValueError("Noma'lum xizmat turi")
        if quantity is None:
            return self.price_essay if kind == "essay" else self.price_slides
        if not 1 <= quantity <= 30:
            raise ValueError("Miqdor 1 dan 30 gacha bo'lishi kerak")
        base = self.price_essay if kind == "essay" else self.price_slides
        return base + (1000 if quantity > 10 else 0) + (1000 if quantity > 20 else 0)


@lru_cache
def get_settings() -> Settings:
    return Settings()
