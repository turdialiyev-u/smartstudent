from __future__ import annotations
import logging
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from app.core.config import Settings
from app.database.models import Order, User
from pathlib import Path
from aiogram.types import FSInputFile
from sqlalchemy import select
from app.database.models import BotAdmin

log = logging.getLogger(__name__)
SERVICE = {"essay": "Mustaqil ish", "slides": "Slayd"}


def who(u: User) -> str:
    return f"{u.first_name} (@{u.username or '-'}, ID {u.telegram_id})"


class Notifier:
    """Adminga bildirishnomalar. Xato bo'lsa asosiy jarayonni to'xtatmaydi."""

    def __init__(self, bot: Bot, settings: Settings):
        self.bot, self.admin_id = bot, settings.admin_id

    async def send(self, text: str, reply_markup=None) -> None:
        if not self.admin_id:
            return
        try:
            await self.bot.send_message(self.admin_id, text[:4000], reply_markup=reply_markup)
        except Exception:
            log.warning("Admin bildirishnomasini yuborib bo'lmadi")

    async def new_user(self, u: User):
        await self.send(f"🆕 Yangi foydalanuvchi: {who(u)}\nTil: {u.language}")

    async def new_order(self, u: User, o: Order):
        pay = "bepul" if o.is_free else f"pullik, {o.price} so'm (to'lov kutilmoqda)"
        await self.send(f"🧾 Yangi buyurtma {o.public_id}\n{who(u)}\nXizmat: {SERVICE.get(o.kind, o.kind)} ({pay})\nMavzu: {o.topic}")

    async def generation(self, u: User, o: Order, ok: bool, err: str = ""):
        await self.send(f"{'✅ Generatsiya muvaffaqiyatli' if ok else '❌ Generatsiya xatosi'}: {o.public_id}\n{who(u)}" + (f"\nXato: {err[:300]}" if err else ""))

    async def generated_files(self, u: User, o: Order, files) -> None:
        """Tayyor hujjatlarni administratorga yuboradi.

        Administratorga yuborishdagi xato foydalanuvchi
        buyurtmasining bajarilishiga ta'sir qilmaydi.
        """
        if not self.admin_id:
            return

        for fmt, path in files:
            path = Path(path)

            if not path.is_file():
                log.warning(
                    "Administratorga yuboriladigan fayl topilmadi: %s",
                    path,
                )
                continue

            try:
                await self.bot.send_document(
                    chat_id=self.admin_id,
                    document=FSInputFile(path),
                    caption=(
                        f"📎 Tayyor hujjat\n"
                        f"Buyurtma: {o.public_id}\n"
                        f"Xizmat: {SERVICE.get(o.kind, o.kind)}\n"
                        f"Foydalanuvchi: {who(u)}\n"
                        f"Mavzu: {o.topic}\n"
                        f"Format: {fmt.upper()}"
                    )[:1024],
                )

            except Exception:
                log.exception(
                    "Administratorga fayl yuborilmadi: "
                    "buyurtma=%s, format=%s",
                    o.public_id,
                    fmt,
                )


    async def payment(self, u: User, o: Order, status: str):
        await self.send(f"💳 To'lov: {status}\nBuyurtma {o.public_id}, {o.price} so'm\n{who(u)}")

    async def support(self, u: User, text: str):
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="✉️ Javob berish", callback_data=f"adm:msg:{u.telegram_id}")]])
        await self.send(f"🆘 Yordam so'rovi\n{who(u)}\n\n{text}", kb)
    async def support_media(self, u: User, message) -> bool:
        """Foydalanuvchining media xabarini adminga nusxalaydi."""
        if not self.admin_id:
            return False

        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="✉️ Javob berish",
                        callback_data=f"adm:msg:{u.telegram_id}",
                    )
                ]
            ]
        )

        try:
            await self.bot.send_message(
                self.admin_id,
                f"🆘 Media murojaat\n{who(u)}\n"
                f"Xabar turi: {message.content_type}",
            )

            await self.bot.copy_message(
                chat_id=self.admin_id,
                from_chat_id=message.chat.id,
                message_id=message.message_id,
                reply_markup=kb,
            )
            return True

        except Exception:
            log.exception("Media murojaatni adminga yuborib bo'lmadi")
            return False



    async def payment_receipt(
        self,
        user: User,
        order: Order,
        payment_id: int,
        message,
        session,
        reply_markup=None,
    ) -> bool:
        """To'lov chekini Owner va barcha adminlarga yuboradi."""

        admin_ids = set()

        if self.admin_id:
            admin_ids.add(self.admin_id)

        result = await session.scalars(
            select(BotAdmin.telegram_id)
        )

        admin_ids.update(result.all())

        if not admin_ids:
            log.warning("To'lov chekini oladigan admin mavjud emas.")
            return False

        sent_count = 0

        for admin_id in admin_ids:
            try:
                await self.bot.send_message(
                    chat_id=admin_id,
                    text=(
                        "🧾 YANGI TO'LOV CHEKI\n\n"
                        f"📦 Buyurtma: {order.public_id}\n"
                        f"💰 Summa: {order.price:,} so'm\n"
                        f"👤 Foydalanuvchi: {who(user)}\n"
                        f"🆔 To'lov ID: {payment_id}\n\n"
                        "⚠️ Bank hisobiga pul tushganini "
                        "tekshirgandan keyingina tasdiqlang."
                    ),
                )

                await self.bot.copy_message(
                    chat_id=admin_id,
                    from_chat_id=message.chat.id,
                    message_id=message.message_id,
                    reply_markup=reply_markup,
                )

                sent_count += 1

            except Exception:
                log.exception(
                    "To'lov cheki adminga yuborilmadi: %s",
                    admin_id,
                )

        return sent_count > 0

