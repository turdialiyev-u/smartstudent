from __future__ import annotations
from datetime import datetime
from sqlalchemy import JSON, BigInteger, Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.database.base import Base, utcnow


def _dt(**kw):
    return mapped_column(DateTime(timezone=True), default=utcnow, **kw)

class PromoCode(Base):
    __tablename__ = "promo_codes"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(128), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )
    created_at: Mapped[datetime] = _dt()

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    first_name: Mapped[str] = mapped_column(String(128), default="")
    username: Mapped[str | None] = mapped_column(String(64), nullable=True)
    language: Mapped[str] = mapped_column(String(2), default="uz")
    is_premium: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    registered_at: Mapped[datetime] = _dt()
    last_active_at: Mapped[datetime] = _dt()
    premium_promo_id: Mapped[int | None] = mapped_column(
        ForeignKey("promo_codes.id"), nullable=True
    )

class Order(Base):
    __tablename__ = "orders"
    id: Mapped[int] = mapped_column(primary_key=True)
    public_id: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(16))  # essay | slides
    subject: Mapped[str] = mapped_column(String(256))
    topic: Mapped[str] = mapped_column(String(256))
    params: Mapped[dict] = mapped_column(JSON, default=dict)
    price: Mapped[int] = mapped_column(Integer, default=0)
    is_free: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(24), index=True)  # awaiting_payment|queued|generating|done|failed
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = _dt()
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)



class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.id"), index=True
    )
    provider: Mapped[str] = mapped_column(String(16))
    external_id: Mapped[str] = mapped_column(
        String(64), unique=True
    )
    pay_url: Mapped[str] = mapped_column(
        String(512), default=""
    )
    amount: Mapped[int] = mapped_column(Integer)

    # To'lov amalga oshiriladigan bank kartasi
    card_id: Mapped[int | None] = mapped_column(
        ForeignKey("payment_cards.id"),
        index=True,
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(16), default="pending"
    )

    # Foydalanuvchi yuborgan to'lov cheki
    receipt_file_id: Mapped[str | None] = mapped_column(
        String(512), nullable=True
    )

    # To'lovni tekshirgan administrator
    reviewed_by: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True
    )

    # Tekshiruv vaqti
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Rad etish sababi
    rejection_reason: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    # Admin chekni necha marta qayta so'ragan
    receipt_retry_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )

    created_at: Mapped[datetime] = _dt()
    paid_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class GeneratedFile(Base):
    __tablename__ = "generated_files"
    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True)
    fmt: Mapped[str] = mapped_column(String(8))
    path: Mapped[str] = mapped_column(String(512))
    size: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = _dt()


class UsageLimit(Base):
    __tablename__ = "usage_limits"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    free_used: Mapped[int] = mapped_column(Integer, default=0)


class SupportMessage(Base):
    __tablename__ = "support_messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    direction: Mapped[str] = mapped_column(String(8))  # user | admin
    text: Mapped[str] = mapped_column(Text)
    answered: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = _dt()
    ticket_id: Mapped[int | None] = mapped_column(
        ForeignKey("support_tickets.id"), nullable=True
    )

class AdminLog(Base):
    __tablename__ = "admin_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(16), index=True)  # action | error
    details: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = _dt()

class BotAdmin(Base):
    __tablename__ = "bot_admins"

    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_id: Mapped[int] = mapped_column(
        BigInteger, unique=True, nullable=False
    )
    added_by: Mapped[int] = mapped_column(BigInteger, nullable=False)
    created_at: Mapped[datetime] = _dt()


class SupportTicket(Base):
    __tablename__ = "support_tickets"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"), index=True, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(16), default="open", server_default="open"
    )
    assigned_admin_id: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True
    )
    created_at: Mapped[datetime] = _dt()
    closed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class PaymentCard(Base):
    """Owner tomonidan boshqariladigan bank kartalari."""
    __tablename__ = "payment_cards"

    id: Mapped[int] = mapped_column(primary_key=True)

    # Karta raqami (faqat karta raqami, CVV yoki PIN emas)
    card_number: Mapped[str] = mapped_column(
        String(19), nullable=False
    )

    # Bir nechta karta bir vaqtda faol bo'lishi mumkin
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=False,
        server_default="false", nullable=False
    )

    # Boshlang'ich hisoblangan qoldiq, so'mda
    opening_balance: Mapped[int] = mapped_column(
        BigInteger, default=0,
        server_default="0", nullable=False
    )

    created_at: Mapped[datetime] = _dt()


class CardTransaction(Base):
    """Karta bo'yicha kirim, chiqim va tuzatishlar."""
    __tablename__ = "card_transactions"

    id: Mapped[int] = mapped_column(primary_key=True)

    card_id: Mapped[int] = mapped_column(
        ForeignKey("payment_cards.id"),
        index=True, nullable=False
    )

    # income | expense | adjustment
    kind: Mapped[str] = mapped_column(
        String(16), nullable=False
    )

    # Musbat yoki manfiy summa, so'mda
    amount: Mapped[int] = mapped_column(
        BigInteger, nullable=False
    )

    # To'lovga bog'liq bo'lsa
    payment_id: Mapped[int | None] = mapped_column(
        ForeignKey("payments.id"),
        unique=True, nullable=True
    )

    # Amalni bajargan Owner yoki admin
    created_by: Mapped[int] = mapped_column(
        BigInteger, nullable=False
    )

    note: Mapped[str] = mapped_column(
        String(500), default=""
    )

    created_at: Mapped[datetime] = _dt()


class OwnerChat(Base):
    """Faqat Owner boshlaydigan shaxsiy suhbat."""

    __tablename__ = "owner_chats"

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        index=True,
        nullable=False,
    )

    owner_telegram_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default="true",
        nullable=False,
    )

    created_at: Mapped[datetime] = _dt()

    closed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class OwnerChatMessage(Base):
    """Owner va foydalanuvchi o'rtasidagi xabarlar tarixi."""

    __tablename__ = "owner_chat_messages"

    id: Mapped[int] = mapped_column(primary_key=True)

    chat_id: Mapped[int] = mapped_column(
        ForeignKey("owner_chats.id"),
        index=True,
        nullable=False,
    )

    direction: Mapped[str] = mapped_column(
        String(8),
        nullable=False,
    )  # owner | user

    content_type: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
    )  # text | photo | video | document | voice | ...

    text: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    telegram_message_id: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    created_at: Mapped[datetime] = _dt()
