import logging

from aiogram import Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import ErrorEvent

from app.database.repositories.support import log_event
from app.localization.texts import t
from app.services.notifier import Notifier

router = Router()
log = logging.getLogger(__name__)


@router.error()
async def on_error(event: ErrorEvent, bot, sm, settings):
    """Kutilmagan xatolarni jurnalga yozadi va adminni xabardor qiladi."""
    exc = event.exception

    # Muddati o'tgan callback so'rovi — foydalanuvchiga xato yubormaymiz.
    if isinstance(exc, TelegramBadRequest):
        error_text = str(exc).lower()

        if "query is too old" in error_text or "query id is invalid" in error_text:
            log.warning("Muddati o'tgan Telegram callback so'rovi: %s", exc)
            return True

    log.exception("Handler xatosi", exc_info=exc)

    desc = f"{type(exc).__name__}: {exc}"[:500]

    try:
        async with sm() as session:
            await log_event(session, "error", desc)
    except Exception:
        log.exception("Xatolikni bazaga yozib bo'lmadi")

    await Notifier(bot, settings).send(f"Bot xatosi:\n{desc}")

    upd = event.update
    target = upd.message or (
        upd.callback_query.message if upd.callback_query else None
    )

    if target:
        try:
            await target.answer(
                t("uz", "error_generic") + "\n" + t("ru", "error_generic")
            )
        except Exception:
            pass

    return True