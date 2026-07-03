"""Фильтры для проверки состояния пользователя."""

from aiogram.filters import BaseFilter
from aiogram.types import CallbackQuery, Message

import database as db


class IsOnboarded(BaseFilter):
    """Пропускает только пользователей, завершивших онбординг."""

    async def __call__(self, event: Message | CallbackQuery) -> bool:
        user = event.from_user
        if not user:
            return False
        profile = await db.get_profile(user.id)
        return bool(profile and profile.get("onboarded"))
