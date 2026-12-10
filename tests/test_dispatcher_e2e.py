
"""Haqiqiy Dispatcher orqali: middleware, filtrlar, FSM marshrutlash (Telegram tarmog'isiz)."""

from datetime import datetime

from aiogram import Bot
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.types import Chat, Message, Update

from app.bot.setup import build_dispatcher
from app.services.ai.mock import MockAIProvider
from app.services.payments.mock import MockPaymentProvider
from app.services.payments.service import PaymentService
from tests.conftest import ADMIN


class RecordingSession(AiohttpSession):
    calls: list = []

    async def make_request(self, bot, method, timeout=None):
        RecordingSession.calls.append(method)

        if type(method).__name__ in ("SendMessage", "SendDocument"):
            return Message.model_construct(
                message_id=1,
                date=datetime.now(),
                chat=Chat(id=1, type="private"),
            )

        return True


def msg(uid, text, n=[0]):
    n[0] += 1

    d = {
        "update_id": n[0],
        "message": {
            "message_id": n[0],
            "date": 1700000000,
            "chat": {
                "id": uid,
                "type": "private",
            },
            "from": {
                "id": uid,
                "is_bot": False,
                "first_name": "Ali",
                "username": "ali",
            },
            "text": text,
        },
    }

    if text.startswith("/"):
        d["message"]["entities"] = [
            {
                "type": "bot_command",
                "offset": 0,
                "length": len(text.split()[0]),
            }
        ]

    return Update.model_validate(d)


def cbq(uid, data, n=[1000]):
    n[0] += 1

    return Update.model_validate(
        {
            "update_id": n[0],
            "callback_query": {
                "id": str(n[0]),
                "chat_instance": "x",
                "data": data,
                "from": {
                    "id": uid,
                    "is_bot": False,
                    "first_name": "Ali",
                    "username": "ali",
                },
                "message": {
                    "message_id": 1,
                    "date": 1700000000,
                    "chat": {
                        "id": uid,
                        "type": "private",
                    },
                },
            },
        }
    )


def texts_to(chat):
    return [
        getattr(m, "text", "") or ""
        for m in RecordingSession.calls
        if type(m).__name__ == "SendMessage"
        and m.chat_id == chat
    ]


def test_full_user_journey_through_dispatcher(run_db):

    async def sc(sm, st):
        RecordingSession.calls = []

        bot = Bot(
            "123456:TEST",
            session=RecordingSession(),
        )

        dp = build_dispatcher(
            st,
            sm,
            MockAIProvider(),
            PaymentService(MockPaymentProvider("s")),
        )

        feed = lambda u: dp.feed_update(bot, u)

        # ==========================================
        # 1. RO'YXATDAN O'TISH
        # ==========================================

        await feed(msg(1, "📝 Mustaqil ish yaratish"))

        assert "/start" in RecordingSession.calls[-1].text

        await feed(msg(1, "/start"))
        await feed(cbq(1, "lang:uz"))

        assert any(
            "Xush kelibsiz" in x
            for x in texts_to(1)
        )

        assert any(
            "🆕" in x
            for x in texts_to(ADMIN)
        )

        # ==========================================
        # 2. UNIVERSAL TITUL VARAQ BILAN
        # MUSTAQIL ISH YARATISH
        # ==========================================

        essay_inputs = (
            "📝 Mustaqil ish yaratish",
            "Fizika",
            "Kvant mexanikasi",
            "6",
            "⏭ O'tkazib yuborish",  # Universitet
            "Elektronika fakulteti",
            "Elektronika kafedrasi",
            "Ali Valiyev",
            "166-23",
            "A. Karimov",
            "Toshkent",
            "2026",
        )

        for value in essay_inputs:
            await feed(msg(1, value))

        docs = [
            m
            for m in RecordingSession.calls
            if type(m).__name__ == "SendDocument"
        ]

        assert len(docs) == 4

        assert any(
            "Tayyor" in x
            for x in texts_to(1)
        )

        # ==========================================
        # 3. FSM O'RTASIDA MENYUNI ALMASHTIRISH
        # ==========================================

        await feed(msg(1, "📝 Mustaqil ish yaratish"))
        await feed(msg(1, "Kimyo"))

        await feed(msg(1, "📊 Slayd yaratish"))

        assert "Fan nomini kiriting" in texts_to(1)[-1]

        # ==========================================
        # 4. SLAYD YARATISH
        # ==========================================

        await feed(msg(1, "AI"))
        await feed(msg(1, "Informatika"))

        # Slaydlar soni
        await feed(cbq(1, "scount:10"))

        # Universitet
        await feed(msg(1, "Toshkent davlat texnika universiteti"))

        # Fakultet
        await feed(msg(1, "Elektronika va avtomatika muhandisligi"))

        # Kafedra
        await feed(msg(1, "Elektron apparaturalar ishlab chiqarish texnologiyasi"))

        # Talaba
        await feed(msg(1, "Ali Valiyev"))

        # Guruh
        await feed(msg(1, "166-23"))

        # O'qituvchi
        await feed(msg(1, "A. Karimov"))

        # Dizayn
        await feed(cbq(1, "sdesign:tech"))

        docs = [
            m
            for m in RecordingSession.calls
            if type(m).__name__ == "SendDocument"
        ]

        # Birinchi buyurtma bepul, ikkinchisi pullik.
        # To'lov tasdiqlanmaguncha yangi fayllar yuborilmasligi kerak.
        assert len(docs) == 4

        from sqlalchemy import select
        from app.database.models import Order

        async with sm() as s:
            orders = (await s.scalars(
                select(Order).order_by(Order.id)
            )).all()

            assert len(orders) == 2
            assert orders[0].status == "done"
            assert orders[0].is_free is True

            assert orders[1].kind == "slides"
            assert orders[1].is_free is False
            assert orders[1].price == 3500
            # Mock AI haqiqiy pullik generatsiya uchun mavjud emas.
            # Bot to'lov talab qilishdan oldin buyurtmani to'xtatishi kerak.
            assert orders[1].status == "failed"
            assert orders[1].error

        # ==========================================
        # 5. MENYU BO'LIMLARI
        # ==========================================

        for btn in (
            "📁 Mening ishlarim",
            "👤 Profilim",
            "💎 Premium va narxlar",
            "🆘 Yordam va aloqa",
        ):
            await feed(msg(1, btn))

        joined = " ".join(texts_to(1))

        assert "So'nggi buyurtmalaringiz" in joined
        assert "Telegram ID: 1" in joined
        assert "2 990" not in joined

        assert "Yordam" in joined

        # ==========================================
        # 6. ADMINISTRATOR HUQUQLARI
        # ==========================================

        n = len(texts_to(ADMIN))

        await feed(msg(1, "/admin"))
        await feed(cbq(1, "adm:stats"))

        assert len(texts_to(ADMIN)) == n

        assert not any(
            "Admin panel" in x
            for x in texts_to(1)
        )

        assert not any(
            "Statistika" in x
            for x in texts_to(1)
        )

        await feed(msg(ADMIN, "/admin"))

        assert any(
            "Admin panel" in x
            for x in texts_to(ADMIN)
        )

    run_db(sc)
