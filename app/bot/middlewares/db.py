from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message
from app.database.repositories import users as users_repo
from app.localization.texts import t


class DbSessionMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        async with data["sm"]() as session:
            data["session"] = session
            return await handler(event, data)


class UserMiddleware(BaseMiddleware):
    """Foydalanuvchini yuklaydi (data['user']). Ro'yxatdan o'tmaganlarni faqat /start, /admin va til tanlashga qo'yadi."""

    async def __call__(self, handler, event, data):
        tg = event.from_user
        user = await users_repo.get_by_tg(data["session"], tg.id) if tg else None
        data["user"] = user
        if user:
            await users_repo.touch(data["session"], user)
            return await handler(event, data)
        allowed = (isinstance(event, Message) and (event.text or "").split("@")[0].split(" ")[0] in ("/start", "/admin", "/admins")) \
            or (isinstance(event, CallbackQuery) and (event.data or "").startswith("lang:"))
        if allowed:
            return await handler(event, data)
        target = event.message if isinstance(event, CallbackQuery) else event
        if target:
            await target.answer(t("uz", "need_start"))
        return None
