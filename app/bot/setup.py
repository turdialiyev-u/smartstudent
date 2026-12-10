
from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from app.bot.handlers import (
    admin,
    admin_management,
    cards_admin,
    errors,
    essay,
    payment,
    premium,
    profile,
    slides,
    start,
    support,
    works,
    promo_admin,
    owner_chat,
)

from app.bot.middlewares.db import (
    DbSessionMiddleware,
    UserMiddleware,
)

from app.services.payments.service import (
    PaymentService,
    get_payment_provider,
)


def build_dispatcher(
    settings,
    sm,
    ai,
    payments: PaymentService | None = None,
) -> Dispatcher:

    payments = payments or PaymentService(
        get_payment_provider(settings)
    )

    dp = Dispatcher(
        storage=MemoryStorage(),
        settings=settings,
        sm=sm,
        ai=ai,
        payments=payments,
    )

    # Ma'lumotlar bazasi middleware'lari
    for observer in (dp.message, dp.callback_query):
        observer.outer_middleware(
            DbSessionMiddleware()
        )
        observer.outer_middleware(
            UserMiddleware()
        )

    # Bot handlerlarini ulash
    dp.include_routers(
        start.router,
        admin.router,
        admin_management.router,
        cards_admin.router,
        promo_admin.router,
        essay.router,
        slides.router,
        works.router,
        payment.router,
        profile.router,
        premium.router,
        support.router,
        owner_chat.router,
        errors.router,
    )

    return dp
