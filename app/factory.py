"""Фабрика Bot/Dispatcher и регистрация роутеров, middleware, команд."""

import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand

from config import TELEGRAM_BOT_TOKEN
from handlers import admin, code_review, daily, fallback, interview, projects, resume, settings, start
from middlewares.error_handler import ErrorHandlerMiddleware
from middlewares.logging_middleware import LoggingMiddleware
from storage.sqlite_storage import SQLiteStorage

logger = logging.getLogger(__name__)

BOT_COMMANDS = [
    BotCommand(command="start", description="Регистрация / главное меню"),
    BotCommand(command="lesson", description="Получить урок"),
    BotCommand(command="voice", description="Озвучить теорию урока"),
    BotCommand(command="review", description="Проверить код"),
    BotCommand(command="project", description="Проект для портфолио"),
    BotCommand(command="interview", description="Mock-собеседование"),
    BotCommand(command="resume", description="Сгенерировать резюме"),
    BotCommand(command="settings", description="Настройки профиля"),
    BotCommand(command="stats", description="Прогресс и статистика"),
    BotCommand(command="cancel", description="Отменить текущее действие"),
    BotCommand(command="help", description="Список команд"),
]


def create_bot_and_dispatcher() -> tuple[Bot, Dispatcher, SQLiteStorage]:
    if not TELEGRAM_BOT_TOKEN:
        raise RuntimeError("Не задана переменная окружения TELEGRAM_BOT_TOKEN")

    bot = Bot(
        token=TELEGRAM_BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    storage = SQLiteStorage()
    dispatcher = Dispatcher(storage=storage)

    dispatcher.update.middleware(LoggingMiddleware())
    dispatcher.update.middleware(ErrorHandlerMiddleware())

    dispatcher.include_router(start.router)
    dispatcher.include_router(daily.router)
    dispatcher.include_router(code_review.router)
    dispatcher.include_router(projects.router)
    dispatcher.include_router(interview.router)
    dispatcher.include_router(resume.router)
    dispatcher.include_router(settings.router)
    dispatcher.include_router(admin.router)
    dispatcher.include_router(fallback.router)

    return bot, dispatcher, storage


async def setup_bot_commands(bot: Bot) -> None:
    await bot.set_my_commands(BOT_COMMANDS)
    logger.info("Команды бота зарегистрированы в Telegram")
