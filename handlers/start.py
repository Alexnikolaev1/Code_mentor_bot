# handlers/start.py
"""Онбординг нового пользователя и команды /start, /help, /cancel."""

import logging

from aiogram import F, Router
from aiogram.filters import Command, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, ReplyKeyboardRemove

import database as db
from config import DEFAULT_DAILY_MINUTES, DEFAULT_REMINDER_TIME, DEFAULT_TIMEZONE, DISCLAIMER
from keyboards.menus import (
    GOAL_MAP,
    HELP_TEXT,
    LEVEL_MAP,
    goal_keyboard,
    language_keyboard,
    level_keyboard,
    main_menu_keyboard,
    minutes_keyboard,
)
from services.gemini_service import GeminiError, generate_roadmap
from states.states import Onboarding
from utils.roadmaps import get_fallback_roadmap
from utils.timezone import is_valid_time

logger = logging.getLogger(__name__)
router = Router(name="start")


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    profile = await db.get_profile(message.from_user.id)
    if profile and profile.get("onboarded"):
        await message.answer(
            f"С возвращением, {profile['name']}! 👋\nВыберите действие в меню ниже.",
            reply_markup=main_menu_keyboard(),
        )
        return

    await db.create_profile(message.from_user.id, message.from_user.first_name or "Ученик")
    await message.answer(DISCLAIMER, reply_markup=ReplyKeyboardRemove())
    await message.answer("Для начала — как мне к вам обращаться? Напишите имя:")
    await state.set_state(Onboarding.waiting_name)


@router.message(Onboarding.waiting_name)
async def process_name(message: Message, state: FSMContext) -> None:
    name = message.text.strip()[:50]
    await state.update_data(name=name)
    await message.answer(
        f"Приятно познакомиться, {name}! Какой язык программирования хотите изучать?",
        reply_markup=language_keyboard(),
    )
    await state.set_state(Onboarding.waiting_language)


@router.message(Onboarding.waiting_language)
async def process_language(message: Message, state: FSMContext) -> None:
    language = message.text.strip()
    if language.lower() == "другое":
        await message.answer("Напишите название языка текстом:")
        return
    await state.update_data(language=language)
    await message.answer("Какой у вас текущий уровень?", reply_markup=level_keyboard())
    await state.set_state(Onboarding.waiting_level)


@router.message(Onboarding.waiting_level)
async def process_level(message: Message, state: FSMContext) -> None:
    level = LEVEL_MAP.get(message.text.strip().lower(), "beginner")
    await state.update_data(level=level)
    await message.answer("Какая у вас основная цель обучения?", reply_markup=goal_keyboard())
    await state.set_state(Onboarding.waiting_goal)


@router.message(Onboarding.waiting_goal)
async def process_goal(message: Message, state: FSMContext) -> None:
    goal = GOAL_MAP.get(message.text.strip().lower(), "employment")
    await state.update_data(goal=goal)
    await message.answer(
        "Сколько минут в день готовы уделять занятиям? (по умолчанию 10)",
        reply_markup=minutes_keyboard(),
    )
    await state.set_state(Onboarding.waiting_minutes)


@router.message(Onboarding.waiting_minutes)
async def process_minutes(message: Message, state: FSMContext) -> None:
    try:
        minutes = int(message.text.strip())
        minutes = max(5, min(minutes, 120))
    except ValueError:
        minutes = DEFAULT_DAILY_MINUTES
    await state.update_data(daily_minutes=minutes)
    await message.answer(
        "В какое время вам удобно получать ежедневный урок? Напишите в формате ЧЧ:ММ "
        f"(например, {DEFAULT_REMINDER_TIME}):",
        reply_markup=ReplyKeyboardRemove(),
    )
    await state.set_state(Onboarding.waiting_time)


@router.message(Onboarding.waiting_time)
async def process_time(message: Message, state: FSMContext) -> None:
    raw_time = message.text.strip()
    if not is_valid_time(raw_time):
        await message.answer(
            f"Не похоже на время. Введите, пожалуйста, в формате ЧЧ:ММ, например {DEFAULT_REMINDER_TIME}"
        )
        return

    data = await state.get_data()
    data["reminder_time"] = raw_time
    await message.answer("Отлично! Генерирую для вас индивидуальную дорожную карту на 3 месяца... 🧭")

    try:
        roadmap = await generate_roadmap(
            user_id=message.from_user.id,
            language=data["language"],
            level=data["level"],
            goal=data["goal"],
        )
    except GeminiError as exc:
        logger.warning("Ошибка генерации roadmap: %s", exc)
        roadmap = get_fallback_roadmap(data["language"], data["level"])
        await message.answer(
            "Не удалось сразу сгенерировать полную карту через AI, но я подготовил стартовый план — "
            "он будет уточняться по ходу занятий."
        )

    first_topic = roadmap["weeks"][0]["topics"][0] if roadmap.get("weeks") else "Введение"

    await db.update_profile(
        message.from_user.id,
        name=data["name"],
        language=data["language"],
        level=data["level"],
        goal=data["goal"],
        daily_minutes=data["daily_minutes"],
        reminder_time=data["reminder_time"],
        timezone=DEFAULT_TIMEZONE,
        current_topic=first_topic,
        onboarded=1,
    )
    await db.set_roadmap(message.from_user.id, roadmap)

    await state.clear()
    await message.answer(
        "🎉 Ваша дорожная карта готова! Я буду присылать вам короткий урок каждый день в "
        f"{data['reminder_time']}. Начнём прямо сейчас?",
        reply_markup=main_menu_keyboard(),
    )


@router.message(Command("help"))
@router.message(F.text == "❓ Помощь")
async def cmd_help(message: Message) -> None:
    await message.answer(HELP_TEXT, reply_markup=main_menu_keyboard())


@router.message(Command("cancel"), StateFilter("*"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    current = await state.get_state()
    if current is None:
        await message.answer("Нечего отменять. Выберите действие в меню.", reply_markup=main_menu_keyboard())
        return
    await state.clear()
    await message.answer("Действие отменено. Выберите, что хотите сделать:", reply_markup=main_menu_keyboard())
