# bot.py
"""Точка входа CODE MENTOR AI: webhook (Railway) или polling (локально)."""

import asyncio
import logging

from aiohttp import web
from aiogram import Bot
from aiogram.fsm.storage.base import BaseStorage
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application

import database as db
from app.factory import create_bot_and_dispatcher, setup_bot_commands
from config import LOG_LEVEL, PORT, USE_WEBHOOK, WEBAPP_HOST, WEBHOOK_PATH, WEBHOOK_URL
from services.http_session import close_session
from services.scheduler import scheduler_loop

logging.basicConfig(
    level=LOG_LEVEL,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


async def _start_background(bot: Bot, storage: BaseStorage) -> asyncio.Task:
    return asyncio.create_task(scheduler_loop(bot, storage))


async def run_polling() -> None:
    bot, dispatcher, storage = create_bot_and_dispatcher()
    await db.init_db()
    await setup_bot_commands(bot)

    scheduler_task = await _start_background(bot, storage)

    logger.info("Бот запущен в режиме polling")
    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dispatcher.start_polling(bot)
    finally:
        scheduler_task.cancel()
        await storage.close()
        await close_session()
        await db.close_db()


async def on_startup(bot: Bot) -> None:
    await db.init_db()
    await setup_bot_commands(bot)
    await bot.set_webhook(WEBHOOK_URL, drop_pending_updates=True)
    logger.info("Webhook установлен: %s", WEBHOOK_URL)


async def on_shutdown(bot: Bot) -> None:
    await bot.delete_webhook()
    await close_session()
    await db.close_db()
    logger.info("Webhook удалён, бот остановлен")


def run_webhook() -> None:
    bot, dispatcher, storage = create_bot_and_dispatcher()

    dispatcher.startup.register(on_startup)
    dispatcher.shutdown.register(on_shutdown)

    app = web.Application()
    SimpleRequestHandler(dispatcher=dispatcher, bot=bot).register(app, path=WEBHOOK_PATH)
    setup_application(app, dispatcher, bot=bot)

    async def _start_scheduler(app: web.Application) -> None:
        app["scheduler_task"] = await _start_background(bot, storage)

    async def _shutdown(app: web.Application) -> None:
        await storage.close()

    app.on_startup.append(_start_scheduler)
    app.on_cleanup.append(_shutdown)

    logger.info("Бот запущен в режиме webhook на порту %s", PORT)
    web.run_app(app, host=WEBAPP_HOST, port=PORT)


if __name__ == "__main__":
    if USE_WEBHOOK:
        run_webhook()
    else:
        asyncio.run(run_polling())
