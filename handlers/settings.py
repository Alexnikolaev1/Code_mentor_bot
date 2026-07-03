# handlers/settings.py
"""Настройки профиля (/settings) и статистика (/stats)."""

import logging

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

import database as db
from filters.onboarded import IsOnboarded
from keyboards.menus import (
    GOAL_LABELS,
    LEVEL_LABELS,
    ONBOARDING_HINT,
    main_menu_keyboard,
    settings_keyboard,
    timezone_keyboard,
)
from states.states import SettingsState
from utils.helpers import exp_to_level, format_roadmap_progress
from utils.timezone import is_valid_time

logger = logging.getLogger(__name__)
router = Router(name="settings")


@router.message(Command("settings"), IsOnboarded())
@router.message(F.text == "⚙️ Настройки", IsOnboarded())
async def cmd_settings(message: Message) -> None:
    profile = await db.get_profile(message.from_user.id)
    text = (
        "⚙️ <b>Ваши текущие настройки:</b>\n\n"
        f"Имя: {profile['name']}\n"
        f"Язык обучения: {profile['language']}\n"
        f"Уровень: {LEVEL_LABELS.get(profile['level'], profile['level'])}\n"
        f"Цель: {GOAL_LABELS.get(profile['goal'], profile['goal'])}\n"
        f"Минут в день: {profile['daily_minutes']}\n"
        f"Время урока: {profile['reminder_time']}\n"
        f"Часовой пояс: {profile.get('timezone', 'Europe/Moscow')}\n"
    )
    await message.answer(text, reply_markup=settings_keyboard())


@router.message(Command("settings"))
@router.message(F.text == "⚙️ Настройки")
async def cmd_settings_not_onboarded(message: Message) -> None:
    await message.answer(ONBOARDING_HINT)


@router.callback_query(F.data == "settings:time")
async def cb_change_time(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.message.answer("Введите новое время в формате ЧЧ:ММ (например, 20:30):")
    await state.set_state(SettingsState.waiting_new_time)
    await callback.answer()


@router.callback_query(F.data == "settings:minutes")
async def cb_change_minutes(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.message.answer("Сколько минут в день хотите заниматься? (число от 5 до 120)")
    await state.set_state(SettingsState.waiting_new_minutes)
    await callback.answer()


@router.callback_query(F.data == "settings:timezone")
async def cb_change_timezone(callback: CallbackQuery) -> None:
    await callback.message.answer("Выберите часовой пояс:", reply_markup=timezone_keyboard())
    await callback.answer()


@router.callback_query(F.data.startswith("settings:tz:"))
async def cb_set_timezone(callback: CallbackQuery) -> None:
    tz = callback.data.split(":", 2)[2]
    await db.update_profile(callback.from_user.id, timezone=tz)
    await callback.message.answer(
        f"Готово! Часовой пояс: {tz}. Уроки будут приходить в {tz}.",
        reply_markup=main_menu_keyboard(),
    )
    await callback.answer()


@router.message(SettingsState.waiting_new_time)
async def process_new_time(message: Message, state: FSMContext) -> None:
    value = message.text.strip()
    if not is_valid_time(value):
        await message.answer("Неверный формат. Введите время как ЧЧ:ММ, например 20:30")
        return

    await db.update_profile(message.from_user.id, reminder_time=value)
    await state.clear()
    await message.answer(f"Готово! Теперь урок будет приходить в {value}.", reply_markup=main_menu_keyboard())


@router.message(SettingsState.waiting_new_minutes)
async def process_new_minutes(message: Message, state: FSMContext) -> None:
    try:
        minutes = int(message.text.strip())
        minutes = max(5, min(minutes, 120))
    except ValueError:
        await message.answer("Введите, пожалуйста, число от 5 до 120.")
        return

    await db.update_profile(message.from_user.id, daily_minutes=minutes)
    await state.clear()
    await message.answer(f"Готово! Теперь план — {minutes} минут в день.", reply_markup=main_menu_keyboard())


@router.message(Command("stats"), IsOnboarded())
@router.message(F.text == "📊 Прогресс", IsOnboarded())
async def cmd_stats(message: Message) -> None:
    profile = await db.get_profile(message.from_user.id)
    stats = await db.get_lesson_stats(message.from_user.id)
    roadmap = await db.get_roadmap(message.from_user.id)
    projects = await db.get_user_projects(message.from_user.id)

    completed_projects = sum(1 for p in projects if p["status"] == "completed")
    progress_text = (
        format_roadmap_progress(roadmap, profile.get("current_topic"))
        if roadmap
        else "Roadmap не найдена."
    )

    text = (
        f"📊 <b>Прогресс {profile['name']}</b>\n\n"
        f"Уровень: {exp_to_level(profile['exp'])} ({profile['exp']} exp)\n"
        f"🔥 Стрик: {profile['streak']} дней\n"
        f"✅ Уроков пройдено: {stats['lessons_completed']}\n"
        f"📁 Проектов: {len(projects)} (завершено: {completed_projects})\n"
        f"📍 Текущая тема: {profile.get('current_topic') or '—'}\n\n"
        f"<b>Дорожная карта:</b>\n{progress_text}"
    )
    await message.answer(text, reply_markup=main_menu_keyboard())


@router.message(Command("stats"))
@router.message(F.text == "📊 Прогресс")
async def cmd_stats_not_onboarded(message: Message) -> None:
    await message.answer(ONBOARDING_HINT)
