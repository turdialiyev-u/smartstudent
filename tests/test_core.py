import asyncio
import logging
import sqlite3
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import select
from app.bot.filters.admin import IsAdmin
from app.core.config import Settings
from app.database.models import AdminLog, GeneratedFile, Payment
from app.database.repositories import orders as orepo, support as srepo, users as urepo
from app.localization.texts import TEXTS
from app.services import orders as osvc
from app.services.ai.base import AIProvider
from app.services.ai.mock import MockAIProvider
from app.services.payments.mock import MockPaymentProvider
from app.services.payments.service import PaymentService
from app.utils.logging import RedactFilter
from app.utils.validators import clean_text, parse_pages
from tests.conftest import ADMIN


async def mk_user(sm, tg=1, lang="uz"):
    async with sm() as s:
        return (await urepo.register(s, tg, "Ali", "ali", lang))[0]


class Broken(AIProvider):
    name = "broken"
    async def generate_essay(self, req): raise RuntimeError("API down")
    async def generate_presentation(self, req): raise RuntimeError("API down")


def P(kind, topic="T"):
    return dict(subject="Fan", topic=topic, pages=6, slide_count=5, design="tech")


def test_registration_and_language(run_db):
    async def sc(sm, st):
        async with sm() as s:
            u, created = await urepo.register(s, 5, "Vali", None, "ru")
            u2, created2 = await urepo.register(s, 5, "Other", "x", "uz")
            assert created and not created2 and u2.id == u.id and u2.language == "ru"
            assert await urepo.count_users(s) == 1 and (await orepo.get_usage(s, u.id)).free_used == 0
            await urepo.set_language(s, u, "uz")
        async with sm() as s:  # ma'lumot saqlanadi
            assert (await urepo.get_by_tg(s, 5)).language == "uz"
    run_db(sc)


def test_shared_free_limit_and_prices(run_db):
    async def sc(sm, st):
        u = await mk_user(sm)
        async with sm() as s:
            first = await osvc.create_order(s, st, u, "slides", P("slides"))
            assert first.is_free and first.price == 0 and first.status == "queued"
            await osvc.run_generation(s, st, MockAIProvider(), first, u)
            assert await orepo.free_left(s, u.id, st.free_limit) == 0
            essay = await osvc.create_order(s, st, u, "essay", P("essay"))
            slides = await osvc.create_order(s, st, u, "slides", P("slides"))
            assert (essay.is_free, essay.price, essay.status) == (False, 3000, "awaiting_payment")
            assert (slides.is_free, slides.price, slides.status) == (False, 3500, "awaiting_payment")
    run_db(sc)


def test_prices_come_from_config(run_db):
    async def sc(sm, st):
        u = await mk_user(sm)
        async with sm() as s:
            o = await osvc.create_order(s, st, u, "essay", P("essay"))
            assert o.price == 111
    run_db(sc, free_limit=0, price_essay=111)


def test_failed_generation_does_not_use_free_limit(run_db):
    async def sc(sm, st):
        u = await mk_user(sm)
        async with sm() as s:
            o = await osvc.create_order(s, st, u, "essay", P("essay"))
            with pytest.raises(osvc.GenerationError):
                await osvc.run_generation(s, st, Broken(), o, u)
            assert o.status == "failed" and (await orepo.get_usage(s, u.id)).free_used == 0
            assert await orepo.free_left(s, u.id, st.free_limit) == st.free_limit
            assert len(await srepo.recent_logs(s, "error")) == 1
    run_db(sc)


def test_inflight_orders_reserve_free_slots(run_db):
    async def sc(sm, st):
        u = await mk_user(sm)
        async with sm() as s:
            flags = [(await osvc.create_order(s, st, u, "essay", P("essay"))).is_free for _ in range(4)]
            assert flags == [True, False, False, False]
            assert await osvc.recover_stuck_orders(s) == 1
            assert await orepo.free_left(s, u.id, st.free_limit) == 1
    run_db(sc)


def test_generation_files_and_records(run_db, tmp_path):
    async def sc(sm, st):
        u = await mk_user(sm)
        async with sm() as s:
            u.is_premium = True
            for kind, fmts in (("essay", {"docx", "pdf"}), ("slides", {"pptx", "pdf"})):
                o = await osvc.create_order(s, st, u, kind, P(kind))
                # Bu test fayl yaratishni tekshiradi; to'lovni boshqa test tekshiradi.
                if o.status == "awaiting_payment":
                    o.status = "queued"
                    await s.flush()
                res = await osvc.run_generation(s, st, MockAIProvider(), o, u)
                assert res.is_demo and o.status == "done" and {f for f, _ in res.files} == fmts
                assert all(p.exists() and p.stat().st_size > 1000 for _, p in res.files)
            assert len((await s.scalars(select(GeneratedFile))).all()) == 4
    run_db(sc)


def test_builder_failure_cleans_files(run_db, monkeypatch):
    def boom(*a, **k): raise OSError("disk")
    monkeypatch.setattr(osvc, "build_pdf", boom)
    async def sc(sm, st):
        u = await mk_user(sm)
        async with sm() as s:
            o = await osvc.create_order(s, st, u, "essay", P("essay"))
            with pytest.raises(osvc.GenerationError):
                await osvc.run_generation(s, st, MockAIProvider(), o, u)
            assert o.status == "failed" and not list((__import__("pathlib").Path(st.generated_dir)).rglob("*.docx"))
    run_db(sc)


def test_payment_verification(run_db):
    async def sc(sm, st):
        u = await mk_user(sm)
        prov = MockPaymentProvider("secret")
        svc = PaymentService(prov)
        async with sm() as s:
            o = await osvc.create_order(s, st, u, "slides", P("slides"))
            assert o.status == "awaiting_payment"
            pay = await svc.start(s, o)
            good = svc.simulate_callback(pay, o)
            bad = [dict(good, signature="x" * 64), dict(good, amount=1),
                   prov.build_callback(pay.external_id, "SS-WRONG", pay.amount),
                   prov.build_callback(pay.external_id, o.public_id, 1),
                   prov.build_callback("MOCK-unknown", o.public_id, pay.amount), {"junk": 1}]
            reasons = [(await svc.process_callback(s, p)).reason for p in bad]
            assert reasons == ["bad_signature", "bad_signature", "order_mismatch", "amount_mismatch", "unknown_payment", "bad_signature"]
            assert o.status == "awaiting_payment"
            assert (await svc.process_callback(s, good)).ok and o.status == "queued"
            again = await svc.process_callback(s, good)  # ikki marta hisoblanmaydi
            assert not again.ok and again.reason == "already_paid"
            assert (await srepo.collect_stats(s))["paid_count"] == 1
            assert (await orepo.paid_total(s, u.id)) == (1, 3500)
    run_db(sc, free_limit=0)


def test_stats_and_logs(run_db):
    async def sc(sm, st):
        u = await mk_user(sm)
        async with sm() as s:
            o = await osvc.create_order(s, st, u, "essay", P("essay"))
            await osvc.run_generation(s, st, MockAIProvider(), o, u)
            stats = await srepo.collect_stats(s)
            assert stats["users"] == 1 and stats["done"] == 1 and stats["free_orders"] == 1 and stats["new_24h"] == 1
            await srepo.log_event(s, "error", "x")
            assert [l.details for l in await srepo.recent_logs(s, "error")] == ["x"]
    run_db(sc)


def test_admin_filter():
    f, st = IsAdmin(), Settings(_env_file=None, admin_id=ADMIN)
    ev = lambda i: SimpleNamespace(from_user=SimpleNamespace(id=i))
    assert asyncio.run(f(ev(ADMIN), st)) and not asyncio.run(f(ev(1), st))
    assert not asyncio.run(f(ev(0), Settings(_env_file=None, admin_id=0)))  # ADMIN_ID yo'q => hech kim admin emas
    assert not asyncio.run(f(SimpleNamespace(from_user=None), st))


def test_texts_and_validators():
    assert set(TEXTS["uz"]) == set(TEXTS["ru"])
    assert clean_text("  Fizika \n\x00 fani ") == "Fizika fani" and clean_text("a") is None and clean_text("x" * 300) is None
    assert parse_pages("10") == 10 and parse_pages("2") is None and parse_pages("abc") is None and parse_pages("31") is None


def test_log_redaction(caplog):
    rec = logging.LogRecord("x", logging.INFO, "", 0, "token 123:ABC used", (), None)
    RedactFilter(["123:ABC"]).filter(rec)
    assert "123:ABC" not in rec.getMessage()


def test_alembic_upgrade(tmp_path, monkeypatch):
    db = tmp_path / "mig.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db}")
    command.upgrade(Config("alembic.ini"), "head")
    names = {r[0] for r in sqlite3.connect(db).execute("select name from sqlite_master where type='table'")}
    assert {"users", "orders", "payments", "generated_files", "usage_limits", "support_messages", "admin_logs"} <= names

def test_all_price_tiers_and_quantities(run_db):
    async def sc(sm, st):
        u = await mk_user(sm)
        async with sm() as s:
            for kind, key, prices in (
                ("essay", "pages", {1: 3000, 5: 3000, 10: 3000, 11: 4000, 20: 4000, 21: 5000, 30: 5000}),
                ("slides", "slide_count", {2: 3500, 5: 3500, 10: 3500, 11: 4500, 20: 4500, 21: 5500, 30: 5500}),
            ):
                for quantity, expected in prices.items():
                    params = P(kind)
                    params[key] = quantity
                    order = await osvc.create_order(s, st, u, kind, params)
                    assert not order.is_free
                    assert order.price == expected, (kind, quantity, order.price)
                    assert order.status == "awaiting_payment"
    run_db(sc, free_limit=0)


def test_invalid_slide_count_rejected():
    from app.services.orders import _validate_order, OrderValidationError

    for count in (0, 1, 31, 100):
        params = {
            "subject": "Informatika",
            "topic": "Sun'iy intellekt",
            "slide_count": count,
        }

        with pytest.raises(OrderValidationError):
            _validate_order("slides", params)

    for count in (2, 5, 10, 20, 30):
        params = {
            "subject": "Informatika",
            "topic": "Sun'iy intellekt",
            "slide_count": count,
        }

        _validate_order("slides", params)
