"""Глобальный перехватчик необработанных исключений в хендлерах."""

import logging
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from keyboards.menus import main_menu_keyboard

logger = logging.getLogger(__name__)

Handler = Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]]


class ErrorHandlerMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Handler,
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        try:
            return await handler(event, data)
        except Exception:
            logger.exception("Необработанная ошибка в хендлере")
            await self._notify_user(event)
            return None

    @staticmethod
    async def _notify_user(event: TelegramObject) -> None:
        text = (
            "⚠️ Что-то пошло не так. Попробуйте ещё раз или напишите /start.\n"
            "Если ошибка повторяется — подождите минуту и повторите запрос."
        )
        if isinstance(event, Message):
            await event.answer(text, reply_markup=main_menu_keyboard())
        elif isinstance(event, CallbackQuery) and event.message:
            await event.message.answer(text, reply_markup=main_menu_keyboard())
            await event.answer()
