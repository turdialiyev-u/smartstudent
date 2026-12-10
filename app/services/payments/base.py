from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class PaymentIntent:
    external_id: str
    pay_url: str


class PaymentProvider(ABC):
    """Click/Payme kabi providerlar shu interfeysni amalga oshiradi (rasmiy merchant API hujjatlari asosida)."""
    name = "base"
    supports_simulation = False

    @abstractmethod
    async def create_payment(self, order_public_id: str, amount: int) -> PaymentIntent: ...

    @abstractmethod
    def verify_callback(self, payload: dict) -> bool:
        """Callback haqiqiyligini (imzo) server tomonida tekshiradi."""
