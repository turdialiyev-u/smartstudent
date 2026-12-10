
from __future__ import annotations

import asyncio
import logging
import secrets
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.database.base import utcnow
from app.database.models import GeneratedFile, Order, UsageLimit, User
from app.database.repositories import orders as repo
from app.database.repositories.support import log_event
from app.services.ai.base import AIProvider, EssayRequest, SlideRequest
from app.services.documents.docx_builder import build_docx
from app.services.documents.pdf_builder import build_pdf
from app.services.presentations.pdf_slides import build_slides_pdf
from app.services.presentations.pptx_builder import build_pptx

log = logging.getLogger(__name__)

ESSAY = "essay"
SLIDES = "slides"

FREE_ACTIVE = ("queued", "generating")

_user_locks: dict[int, asyncio.Lock] = defaultdict(asyncio.Lock)
_gen_sem: asyncio.Semaphore | None = None


class GenerationError(Exception):
    pass


class OrderValidationError(ValueError):
    pass


@dataclass
class GenerationResult:
    files: list[tuple[str, Path]]
    is_demo: bool


def _validate_order(kind: str, params: dict) -> None:
    if kind not in (ESSAY, SLIDES):
        raise OrderValidationError("Noto'g'ri buyurtma turi.")

    if not isinstance(params, dict):
        raise OrderValidationError("Buyurtma parametrlari noto'g'ri.")

    subject = str(params.get("subject", "")).strip()
    topic = str(params.get("topic", "")).strip()

    if not subject or len(subject) > 256:
        raise OrderValidationError("Fan nomi noto'g'ri.")

    if not topic or len(topic) > 256:
        raise OrderValidationError("Mavzu noto'g'ri.")

    if kind == ESSAY:
        try:
            pages = int(params.get("pages", 10))
        except (TypeError, ValueError):
            raise OrderValidationError("Sahifalar soni noto'g'ri.")

        if not 1 <= pages <= 30:
            raise OrderValidationError("Sahifalar soni noto'g'ri.")

    elif kind == SLIDES:
        try:
            count = int(params.get("slide_count", 10))
        except (TypeError, ValueError):
            raise OrderValidationError("Slaydlar soni noto'g'ri.")

        if not 2 <= count <= 30:
            raise OrderValidationError(
                "Slaydlar soni 2 dan 30 tagacha bo'lishi kerak."
            )


@dataclass
class GenerationAvailability:
    available: bool
    reason: str = ""


async def check_generation_available(
    settings: Settings,
    ai: AIProvider,
    kind: str,
    params: dict,
) -> GenerationAvailability:
    """
    To'lovdan oldin buyurtmaning texnik jihatdan
    bajarilish imkoniyatini tekshiradi.

    Bu funksiya AI generatsiyasini boshlamaydi.
    """

    # 1. Buyurtma parametrlarini tekshirish
    try:
        _validate_order(kind, params)
    except (OrderValidationError, ValueError) as error:
        return GenerationAvailability(
            available=False,
            reason=str(error),
        )

    # 2. AI provayder mavjudligini tekshirish
    if ai is None:
        return GenerationAvailability(
            available=False,
            reason="AI xizmati mavjud emas.",
        )

    # 3. Demo provayderni haqiqiy AI deb qabul qilmaslik
    if getattr(ai, "is_demo", True):
        return GenerationAvailability(
            available=False,
            reason="Haqiqiy AI xizmati hozircha mavjud emas.",
        )

    # 4. Fayllar saqlanadigan papkani tekshirish
    try:
        output_dir = Path(settings.generated_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # Yozish huquqini tekshirish
        test_file = output_dir / (
            ".write_test_" + secrets.token_hex(8)
        )

        try:
            with test_file.open("x", encoding="utf-8") as f:
                f.write("ok")
        finally:
            test_file.unlink(missing_ok=True)

    except OSError:
        return GenerationAvailability(
            available=False,
            reason="Fayllarni saqlash tizimi tayyor emas.",
        )

    return GenerationAvailability(
        available=True,
        reason="Dastlabki texnik tekshiruv muvaffaqiyatli.",
    )


async def create_order(
    session: AsyncSession,
    settings: Settings,
    user: User,
    kind: str,
    params: dict,
) -> Order:
    """Buyurtma yaratadi va bepul limitni tekshiradi."""

    _validate_order(kind, params)

    async with _user_locks[user.id]:
        try:
            usage = await session.scalar(
                select(UsageLimit)
                .where(UsageLimit.user_id == user.id)
                .with_for_update()
            )

            if usage is None:
                usage = UsageLimit(
                    user_id=user.id,
                    free_used=0,
                )
                session.add(usage)
                await session.flush()

            # Barcha faol bepul buyurtmalarni sanash.
            active_count = await session.scalar(
                select(func.count())
                .select_from(Order)
                .where(
                    Order.user_id == user.id,
                    Order.is_free.is_(True),
                    Order.status.in_(FREE_ACTIVE),
                )
            )

            active_reserved = active_count or 0

            # Ishlatilgan va hozir bajarilayotgan bepul buyurtmalar.
            free_available = (
                usage.free_used + active_reserved < settings.free_limit
            )

            is_premium = bool(user.is_premium)
            is_free = settings.free_mode or is_premium or free_available

            clean_params = dict(params)
            clean_params["subject"] = str(params["subject"]).strip()
            clean_params["topic"] = str(params["topic"]).strip()

            if is_premium or settings.free_mode:
                clean_params["_premium_order"] = True

            order = Order(
                public_id="SS-" + secrets.token_hex(4).upper(),
                user_id=user.id,
                kind=kind,
                subject=clean_params["subject"],
                topic=clean_params["topic"],
                params=clean_params,
                price=0 if is_free else settings.price_for(
                    kind,
                    int(params["pages"] if kind == ESSAY else params["slide_count"]),
                ),
                is_free=is_free,
                status="queued" if is_free else "awaiting_payment",
            )

            session.add(order)
            await session.commit()
            await session.refresh(order)

            return order

        except Exception:
            await session.rollback()
            raise


async def mark_success(
    session: AsyncSession,
    order: Order,
    files: list[tuple[str, Path]],
) -> None:
    if order.status == "done":
        return

    try:
        for fmt, path in files:
            session.add(
                GeneratedFile(
                    order_id=order.id,
                    fmt=fmt,
                    path=str(path),
                    size=path.stat().st_size,
                )
            )

        order.status = "done"
        order.completed_at = utcnow()
        order.error = None

        if order.is_free and not order.params.get("_premium_order", False):
            usage = await repo.get_usage(session, order.user_id)
            usage.free_used += 1

        session.add(order)
        await session.commit()

    except Exception:
        await session.rollback()
        raise


async def mark_failed(
    session: AsyncSession,
    order: Order,
    error: str,
) -> None:
    await session.rollback()

    order.status = "failed"
    order.error = error[:500]

    session.add(order)
    await session.commit()


async def recover_stuck_orders(session: AsyncSession) -> int:
    """Bot qayta ishga tushganda yarim qolgan buyurtmalarni tiklaydi."""

    result = await session.execute(
        update(Order)
        .where(Order.status.in_(FREE_ACTIVE))
        .values(
            status="failed",
            error="interrupted by restart",
        )
    )

    await session.commit()
    return result.rowcount or 0


async def _build_files(
    settings: Settings,
    ai: AIProvider,
    order: Order,
    lang: str,
    base: Path,
) -> GenerationResult:

    params = order.params
    created: list[tuple[str, Path]] = []

    try:
        if order.kind == ESSAY:
            content = await ai.generate_essay(
                EssayRequest(
                    order.subject,
                    order.topic,
                    int(params.get("pages", 10)),
                    lang,
                )
            )


            kwargs = {
                "university": params.get("university", ""),
                "faculty": params.get("faculty", ""),
                "department": params.get("department", ""),
                "student": params.get("student", ""),
                "group": params.get("group", ""),
                "teacher": params.get("teacher", ""),
                "city": params.get("city", ""),
                "year": params.get("year", ""),
            }


            jobs = (
                ("docx", build_docx, kwargs),
                ("pdf", build_pdf, kwargs),
            )


        elif order.kind == SLIDES:

            content = await ai.generate_presentation(

                SlideRequest(

                    order.subject,

                    order.topic,

                    int(params.get("slide_count", 10)),

                    lang,

                )

            )

            # Foydalanuvchi kiritgan ism-familiyani uzatish

            content.student = params.get("student", "")

            kwargs = {

                "design": params.get("design", "minimal"),

            }

            jobs = (
                ("pptx", build_pptx, kwargs),
                ("pdf", build_slides_pdf, kwargs),
            )

        else:
            raise OrderValidationError("Noma'lum buyurtma turi.")

        # Pullik buyurtmada namunaviy AI natijasini
        # haqiqiy tayyor fayl sifatida qabul qilmaymiz.
        if not order.is_free and content.is_demo:
            raise GenerationError(
                "Haqiqiy AI xizmati javob bermadi. "
                "Pullik buyurtma uchun demo fayl "
                "yaratishga ruxsat berilmaydi."
            )

        for fmt, builder, builder_kwargs in jobs:
            path = base.with_suffix("." + fmt)
            created.append((fmt, path))

            await asyncio.to_thread(
                builder,
                content,
                path,
                **builder_kwargs,
            )

        return GenerationResult(
            files=created,
            is_demo=content.is_demo,
        )

    except Exception:
        for _, path in created:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                log.exception("Faylni tozalashda xato: %s", path)

        raise


async def run_generation(
    session: AsyncSession,
    settings: Settings,
    ai: AIProvider,
    order: Order,
    user: User,
) -> GenerationResult:

    global _gen_sem

    if _gen_sem is None:
        _gen_sem = asyncio.Semaphore(3)


    # Buyurtmani faqat bir marta generatsiyaga olish.
    # Parallel so'rovlar bir xil buyurtmani boshlay olmaydi.
    result = await session.execute(
        update(Order)
        .where(
            Order.id == order.id,
            Order.status == "queued",
        )
        .values(status="generating")
        .execution_options(synchronize_session="fetch")
    )

    if result.rowcount != 1:
        await session.rollback()
        raise GenerationError(
            "Buyurtma generatsiyasi allaqachon boshlangan "
            "yoki buyurtma holati mos emas."
        )

    await session.commit()


    output_dir = Path(settings.generated_dir) / str(user.telegram_id)
    output_dir.mkdir(parents=True, exist_ok=True)

    try:
        async with _gen_sem:
            result = await _build_files(
                settings,
                ai,
                order,
                user.language,
                output_dir / order.public_id,
            )

        await mark_success(session, order, result.files)
        return result

    except Exception as error:
        log.exception(
            "Generatsiya xatosi: %s",
            order.public_id,
        )

        await mark_failed(
            session,
            order,
            f"{type(error).__name__}: {error}",
        )

        await log_event(
            session,
            "error",
            f"order {order.public_id}: "
            f"{type(error).__name__}: {error}",
        )

        raise GenerationError(str(error)) from error
