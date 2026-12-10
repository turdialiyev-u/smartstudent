from types import SimpleNamespace
from unittest.mock import AsyncMock
from sqlalchemy import select
from aiogram.exceptions import TelegramForbiddenError
from aiogram.types import Message
from app.bot.handlers import admin, errors, essay, payment, profile, slides, start, support, works
from app.bot.middlewares.db import UserMiddleware
from app.database.models import Order, SupportMessage
from app.database.repositories import orders as orepo, support as srepo, users as urepo
from app.localization.texts import t
from app.services.ai.mock import MockAIProvider
from app.services.payments.mock import MockPaymentProvider
from app.services.payments.service import PaymentService
from tests.conftest import ADMIN, fake_cb, fake_msg, fsm, sent

AI = MockAIProvider()

class FakeRealAI(MockAIProvider):
    """
    Faqat avtomatik testlar uchun.
    API chaqirmaydi, lekin haqiqiy AI
    natijasini taqlid qiladi.
    """

    name = "fake-real-ai"
    is_demo = False

    async def generate_essay(self, req):
        result = await super().generate_essay(req)
        result.is_demo = False
        result.provider = self.name
        return result

    async def generate_presentation(self, req):
        result = await super().generate_presentation(req)
        result.is_demo = False
        result.provider = self.name
        return result


REAL_AI = FakeRealAI()


def pay_svc():
    return PaymentService(MockPaymentProvider("s"))


async def register(sm, st, bot, uid=1, lang="uz"):
    async with sm() as s:
        cb = fake_cb(f"lang:{lang}", uid)
        await start.pick_language(cb, fsm(uid), s, bot, st, None)
        return await urepo.get_by_tg(s, uid)


def test_start_language_registration_menu(run_db):
    async def sc(sm, st):
        bot = AsyncMock()
        async with sm() as s:
            m = fake_msg("/start")
            await start.cmd_start(m, fsm(), None)  # birinchi marta: til tanlash
            assert "Выберите язык" in m.answer.call_args.args[0]
        u = await register(sm, st, bot, lang="ru")
        assert u.language == "ru" and u.username == "ali"
        assert any("🆕" in x[1] for x in sent(bot, ADMIN))  # admin bildirishnoma
        before = len(sent(bot, ADMIN))
        m = fake_msg("/start")
        await start.cmd_start(m, fsm(), u)  # qayta ro'yxatdan o'tkazmaydi
        assert m.answer.call_args.args[0] == t("ru", "menu_hint") and len(sent(bot, ADMIN)) == before
        async with sm() as s:  # profildan tilni o'zgartirish
            await start.pick_language(fake_cb("lang:uz"), fsm(), s, bot, st, u)
            assert (await urepo.get_by_tg(s, 1)).language == "uz"
    run_db(sc)



def test_essay_flow_free_and_invalid_input(run_db):
    async def sc(sm, st):
        bot, state = AsyncMock(), fsm()
        u = await register(sm, st, bot)

        async with sm() as s:
            await essay.essay_start(fake_msg("📝"), state, u)
            await essay.e_subject(fake_msg("Fizika"), state, u)
            await essay.e_topic(fake_msg("Kvant"), state, u)

            # Noto'g'ri sahifalar soni
            bad = fake_msg("abc")
            await essay.e_pages(bad, state, u)

            assert "3" in bad.answer.call_args.args[0]
            assert await state.get_state() == essay.EssayForm.pages.state

            # To'g'ri sahifalar soni
            await essay.e_pages(fake_msg("6"), state, u)

            # Universal titul varaq ma'lumotlari
            await essay.e_university(
                fake_msg(t("uz", "btn_skip")), state, u
            )

            await essay.e_faculty(
                fake_msg("Elektronika fakulteti"), state, u
            )

            await essay.e_department(
                fake_msg("Elektronika kafedrasi"), state, u
            )

            await essay.e_student(
                fake_msg("Ali Valiyev"), state, u
            )

            await essay.e_group(
                fake_msg("166-23"),
                state, s, bot, st, AI, pay_svc(), u
            )

            await essay.e_teacher(
                fake_msg("A. Karimov"), state, u
            )

            await essay.e_city(
                fake_msg("Toshkent"), state, u
            )

            # Noto'g'ri yilni tekshirish
            bad_year = fake_msg("abc")

            await essay.e_year(
                bad_year,
                state, s, bot, st, AI, pay_svc(), u
            )

            assert await state.get_state() == essay.EssayForm.year.state
            assert bot.send_document.await_count == 0

            # To'g'ri yil va buyurtmani yakunlash
            await essay.e_year(
                fake_msg("2026"),
                state, s, bot, st, AI, pay_svc(), u
            )

            assert await state.get_state() is None

            # DOCX va PDF yuborilganini tekshirish
            assert bot.send_document.await_count == 4

            assert "DEMO" in sent(bot, 1)[-1][1]
            assert "0/1" in sent(bot, 1)[-1][1]

            # Ma'lumotlar bazasini tekshirish
            order = (await s.scalars(select(Order))).one()

            assert order.status == "done"
            assert order.is_free

            assert order.params["university"] == ""
            assert order.params["faculty"] == "Elektronika fakulteti"
            assert order.params["department"] == "Elektronika kafedrasi"
            assert order.params["student"] == "Ali Valiyev"
            assert order.params["group"] == "166-23"
            assert order.params["teacher"] == "A. Karimov"
            assert order.params["city"] == "Toshkent"
            assert order.params["year"] == "2026"

            # Administrator xabarlari
            texts_admin = " ".join(
                x[1] for x in sent(bot, ADMIN)
            )

            assert "Yangi buyurtma" in texts_admin
            assert "Generatsiya muvaffaqiyatli" in texts_admin
            assert "Kvant" in texts_admin

    run_db(sc)



def test_slides_paid_flow_with_mock_payment(run_db):
    async def sc(sm, st):
        bot, state, pays = AsyncMock(), fsm(), pay_svc()
        u = await register(sm, st, bot)
        async with sm() as s:
            await slides.slides_start(fake_msg("📊"), state, u)
            await slides.s_topic(fake_msg("Sun'iy intellekt"), state, u)
            await slides.s_subject(fake_msg("Informatika"), state, u)
            await slides.s_count(fake_cb("scount:5"), state, u)
            await slides.s_design(fake_cb("sdesign:creative"), state, s, bot, st, REAL_AI, pays, u)
            assert bot.send_document.await_count == 0
            o = (await s.scalars(select(Order))).one()
            assert o.status == "awaiting_payment" and o.price == 3500 and o.public_id in sent(bot, 1)[-1][1]
            assert "3500" in sent(bot, 1)[-1][1]
            cb = fake_cb(f"paytest:{o.public_id}")
            await payment.pay_test(cb, s, bot, st, REAL_AI, pays, u)
            assert o.status == "done" and bot.send_document.await_count == 4
            cb2 = fake_cb(f"paytest:{o.public_id}")  # ikkinchi marta hisobga olinmaydi
            await payment.pay_test(cb2, s, bot, st, AI, pays, u)
            assert cb2.message.answer.call_args.args[0] == t("uz", "pay_already") and bot.send_document.await_count == 4
            assert any("To'lov" in x[1] for x in sent(bot, ADMIN))
    run_db(sc, free_limit=0)


def test_paid_failure_then_retry_and_works(run_db):
    async def sc(sm, st):
        bot, pays = AsyncMock(), pay_svc()
        u = await register(sm, st, bot)
        async with sm() as s:
            from app.bot.handlers.flow import submit_order
            from app.services.ai.factory import ResilientProvider
            from tests.test_core import Broken
            o = await submit_order(bot, st, Broken(), s, pays, u, "essay", dict(subject="F", topic="T", pages=5))
            await payment.pay_test(fake_cb(f"paytest:{o.public_id}"), s, bot, st, Broken(), pays, u)
            assert o.status == "failed" and "To'lovingiz saqlangan" in sent(bot, 1)[-1][1]
            cb = fake_cb(f"work:{o.public_id}")
            await works.open_work(cb, s, bot, u, pays)
            assert cb.message.answer.call_args.kwargs["reply_markup"].inline_keyboard[0][0].callback_data == f"retry:{o.public_id}"
            await works.retry_order(fake_cb(f"retry:{o.public_id}"), s, bot, st, REAL_AI, u)
            assert o.status == "done" and bot.send_document.await_count == 4
            cb = fake_cb(f"work:{o.public_id}")
            await works.open_work(cb, s, bot, u, pays)
            assert bot.send_document.await_count == 6  # "Mening ishlarim" orqali qayta olish
            m = fake_msg("📁")
            await works.my_works(m, fsm(), s, u)
            assert o.public_id in m.answer.call_args.kwargs["reply_markup"].inline_keyboard[0][0].text
            other = await register(sm, st, bot, uid=2)  # boshqa foydalanuvchi buyurtmasini ocholmaydi
            cb = fake_cb(f"work:{o.public_id}", 2)
            await works.open_work(cb, s, bot, other, pays)
            assert cb.message.answer.call_args.args[0] == t("uz", "order_not_found")
    run_db(sc, free_limit=0)


def test_profile_and_support(run_db):
    async def sc(sm, st):
        bot = AsyncMock()
        u = await register(sm, st, bot)
        async with sm() as s:
            m = fake_msg("👤")
            await profile.profile(m, fsm(), s, st, u)
            txt = m.answer.call_args.args[0]
            assert "Telegram ID: 1" in txt and "@ali" in txt and "0/1" in txt
            state = fsm()
            await support.support_new(fake_cb("support:new"), state, u)
            await support.support_text(fake_msg("Yordam kerak"), state, s, bot, st, u)
            assert (await s.scalars(select(SupportMessage))).one().text == "Yordam kerak"
            assert any("🆘" in x[1] and "Yordam kerak" in x[1] for x in sent(bot, ADMIN))
    run_db(sc)




def test_admin_panel_actions(run_db):
    async def sc(sm, st):
        bot = AsyncMock()
        await register(sm, st, bot)

        async with sm() as s:
            # 1. Statistika
            cb = fake_cb("adm:stats", ADMIN)
            await admin.stats(cb, s)

            assert (
                "Foydalanuvchilar: 1"
                in cb.message.answer.call_args.args[0]
            )

            # 2. ID orqali qidirish
            state = fsm(ADMIN)

            await admin.search_start(
                fake_cb("adm:search", ADMIN),
                state,
            )

            m = fake_msg("1", ADMIN)
            await admin.search_do(m, state, s, st)

            assert "ID 1" in m.answer.call_args.args[0]

            # 3. Bitta foydalanuvchiga xabar
            await admin.msg_start(
                fake_cb("adm:msg:1", ADMIN),
                state,
            )

            await admin.msg_send(
                fake_msg("Salom, javob", ADMIN),
                state,
                s,
                bot,
            )

            assert any(
                "Salom, javob" in x[1]
                for x in sent(bot, 1)
            )

            # 4. Ommaviy xabarni boshlash
            await admin.bc_start(
                fake_cb("adm:bc", ADMIN),
                state,
            )

            # 5. Matnli e'lonni tayyorlash
            message = fake_msg("E'lon!", ADMIN)
            message.chat = SimpleNamespace(id=ADMIN)
            message.message_id = 100
            message.content_type = "text"
            message.media_group_id = None

            await admin.bc_preview(
                message,
                state,
                s,
                bot,
            )

            data = await state.get_data()

            assert data["broadcast_ready"] is True
            assert data["broadcast_type"] == "text"

            # 6. Tasdiqlab yuborish
            cb = fake_cb("adm:bc:yes", ADMIN)

            await admin.bc_confirm(
                cb,
                state,
                s,
                bot,
            )

            assert "Yuborildi: 1" in (
                cb.message.answer.call_args.args[0]
            )

            assert any(
                call.kwargs.get("chat_id") == 1
                for call in bot.copy_message.call_args_list
            )

            # 7. Bloklagan foydalanuvchi
            await state.update_data(
                broadcast_chat_id=ADMIN,
                broadcast_message_id=101,
                broadcast_type="text",
                broadcast_ready=True,
            )

            bot.copy_message.side_effect = TelegramForbiddenError(
                method=None,
                message="blocked",
            )

            cb = fake_cb("adm:bc:yes", ADMIN)

            await admin.bc_confirm(
                cb,
                state,
                s,
                bot,
            )

            assert "Yuborilmadi: 1" in (
                cb.message.answer.call_args.args[0]
            )

            # 8. Bekor qilish
            bot.copy_message.side_effect = None

            await state.update_data(
                broadcast_chat_id=ADMIN,
                broadcast_message_id=102,
                broadcast_type="text",
                broadcast_ready=True,
            )

            cb = fake_cb("adm:bc:no", ADMIN)

            await admin.bc_confirm(
                cb,
                state,
                s,
                bot,
            )

            assert "bekor qilindi" in (
                cb.message.answer.call_args.args[0].lower()
            )

    run_db(sc)




class FakeMessage(Message):
    async def answer(self, *a, **k):
        FakeMessage.replies.append(a[0])


def test_gate_blocks_unregistered_users(run_db):
    async def sc(sm, st):
        FakeMessage.replies, mw, called = [], UserMiddleware(), AsyncMock(return_value="ok")
        mk = lambda text, uid: FakeMessage.model_construct(text=text, from_user=SimpleNamespace(id=uid))
        async with sm() as s:
            await mw(called, mk("📝 Mustaqil ish", 9), {"session": s})  # ro'yxatdan o'tmagan
            assert not called.await_count and FakeMessage.replies == [t("uz", "need_start")]
            await mw(called, mk("/start", 9), {"session": s})  # /start ruxsat
            assert called.await_count == 1
            await urepo.register(s, 9, "A", None, "uz")
            data = {"session": s}
            await mw(called, mk("📝 Mustaqil ish", 9), data)  # ro'yxatdan o'tgan
            assert called.await_count == 2 and data["user"].telegram_id == 9
    run_db(sc)


def test_error_handler_logs_and_notifies(run_db):
    async def sc(sm, st):
        bot = AsyncMock()
        ev = SimpleNamespace(exception=RuntimeError("boom"), update=SimpleNamespace(message=SimpleNamespace(answer=AsyncMock()), callback_query=None))
        assert await errors.on_error(ev, bot, sm, st) is True
        assert "boom" in " ".join(x[1] for x in sent(bot, ADMIN)) and ev.update.message.answer.await_count == 1
        async with sm() as s:
            assert "boom" in (await srepo.recent_logs(s, "error"))[0].details
    run_db(sc)

