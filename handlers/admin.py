"""Админ-команды: статистика бота и рассылка."""

import logging

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

import database as db
from filters.admin import IsAdmin

logger = logging.getLogger(__name__)
router = Router(name="admin")


@router.message(Command("admin"), IsAdmin())
async def cmd_admin_help(message: Message) -> None:
    await message.answer(
        "🔧 <b>Админ-панель</b>\n\n"
        "/admin_stats — статистика бота\n"
        "/admin_broadcast &lt;текст&gt; — рассылка всем пользователям"
    )


@router.message(Command("admin_stats"), IsAdmin())
async def cmd_admin_stats(message: Message) -> None:
    stats = await db.get_bot_stats()
    await message.answer(
        "📊 <b>Статистика бота</b>\n\n"
        f"👥 Пользователей (всего): {stats['total_users']}\n"
        f"✅ Завершили онбординг: {stats['onboarded_users']}\n"
        f"📖 Уроков пройдено: {stats['total_lessons']}\n"
        f"📁 Проектов: {stats['total_projects']}\n"
        f"🎤 Собеседований: {stats['total_interviews']}\n"
        f"💾 Записей в кэше: {stats['cache_entries']}"
    )


@router.message(Command("admin_broadcast"), IsAdmin())
async def cmd_admin_broadcast(message: Message) -> None:
    text = (message.text or "").removeprefix("/admin_broadcast").strip()
    if not text:
        await message.answer("Использование: /admin_broadcast &lt;текст сообщения&gt;")
        return

    profiles = await db.get_all_profiles()
    sent, failed = 0, 0
    for profile in profiles:
        try:
            await message.bot.send_message(profile["user_id"], text)
            sent += 1
        except Exception as exc:
            logger.warning("Broadcast failed user_id=%s: %s", profile["user_id"], exc)
            failed += 1

    await message.answer(f"Рассылка завершена: отправлено {sent}, ошибок {failed}.")
