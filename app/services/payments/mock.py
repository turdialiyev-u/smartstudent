from __future__ import annotations
import hashlib
import hmac
import secrets
from .base import PaymentIntent, PaymentProvider


class MockPaymentProvider(PaymentProvider):
    """TEST provider: haqiqiy pul harakatlanmaydi. Callback HMAC imzosi bilan tekshiriladi."""
    name = "mock"
    supports_simulation = True

    def __init__(self, secret: str = ""):
        self._secret = (secret or secrets.token_hex(16)).encode()

    def _sign(self, external_id: str, order_id: str, amount: int) -> str:
        return hmac.new(self._secret, f"{external_id}|{order_id}|{amount}".encode(), hashlib.sha256).hexdigest()

    async def create_payment(self, order_public_id: str, amount: int) -> PaymentIntent:
        ext = "MOCK-" + secrets.token_hex(8)
        return PaymentIntent(ext, f"mock://pay/{ext}")

    def build_callback(self, external_id: str, order_id: str, amount: int) -> dict:
        """Provider tomonidan yuboriladigan callbackni taqlid qiladi (faqat test rejimi)."""
        return dict(external_id=external_id, order_id=order_id, amount=amount, signature=self._sign(external_id, order_id, amount))

    def verify_callback(self, payload: dict) -> bool:
        try:
            expected = self._sign(str(payload["external_id"]), str(payload["order_id"]), int(payload["amount"]))
            return hmac.compare_digest(expected, str(payload.get("signature", "")))
        except (KeyError, ValueError, TypeError):
            return False
