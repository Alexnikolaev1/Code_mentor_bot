"""
Планировщик фоновых задач: ежедневные уроки, напоминания, очистка кэша.
"""

import asyncio
import logging
from datetime import datetime, timedelta

import aioschedule
from aiogram import Bot
from aiogram.fsm.storage.base import BaseStorage

import database as db
from handlers import daily
from utils.timezone import local_time_str, today_local

logger = logging.getLogger(__name__)


async def send_scheduled_lessons(bot: Bot, storage: BaseStorage) -> None:
    profiles = await db.get_all_profiles()
    for profile in profiles:
        tz = profile.get("timezone") or "Europe/Moscow"
        reminder = profile.get("reminder_time")
        if not reminder or local_time_str(tz) != reminder:
            continue
        user_id = profile["user_id"]
        try:
            await daily.send_daily_lesson_to_user(bot, user_id, user_id, storage)
        except Exception as exc:
            logger.error("Ошибка отправки урока user_id=%s: %s", user_id, exc)


async def check_inactive_users(bot: Bot) -> None:
    profiles = await db.get_all_profiles()
    for profile in profiles:
        user_id = profile["user_id"]
        tz = profile.get("timezone") or "Europe/Moscow"
        last_lesson = profile.get("last_lesson_date")
        if not last_lesson:
            continue

        try:
            last_date = datetime.fromisoformat(last_lesson).date()
        except ValueError:
            continue

        today = today_local(tz)
        if (today - last_date) < timedelta(days=2):
            continue

        last_nudge = profile.get("last_nudge_date")
        if last_nudge:
            try:
                if (today - datetime.fromisoformat(last_nudge).date()).days < 3:
                    continue
            except ValueError:
                pass

        try:
            await bot.send_message(
                user_id,
                "Привет! 👋 Заметил, что вы давно не занимались — это нормально.\n\n"
                "Даже 10 минут в день помогают не потерять темп. "
                "Напишите /lesson, когда будете готовы продолжить!",
            )
            await db.update_profile(user_id, last_nudge_date=today.isoformat())
        except Exception as exc:
            logger.warning("Не удалось отправить напоминание user_id=%s: %s", user_id, exc)


async def purge_expired_cache() -> None:
    removed = await db.cache_purge_expired()
    if removed:
        logger.info("Очищено просроченных записей кэша: %d", removed)


async def scheduler_loop(bot: Bot, storage: BaseStorage) -> None:
    aioschedule.every(1).minutes.do(send_scheduled_lessons, bot, storage)
    aioschedule.every().day.at("12:00").do(check_inactive_users, bot)
    aioschedule.every().day.at("03:00").do(purge_expired_cache)

    while True:
        await aioschedule.run_pending()
        await asyncio.sleep(20)
