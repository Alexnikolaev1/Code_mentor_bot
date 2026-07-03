"""Логирование входящих апдейтов для отладки."""

import logging
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

logger = logging.getLogger(__name__)


class LoggingMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if isinstance(event, Message) and event.from_user:
            preview = (event.text or event.caption or f"[{event.content_type}]")[:80]
            logger.debug("Message user=%s text=%r", event.from_user.id, preview)
        elif isinstance(event, CallbackQuery) and event.from_user:
            logger.debug("Callback user=%s data=%r", event.from_user.id, event.data)
        return await handler(event, data)
