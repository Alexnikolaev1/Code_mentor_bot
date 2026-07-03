# handlers/resume.py
"""Генерация резюме и сопроводительного письма."""

import logging

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import Message

import database as db
from filters.onboarded import IsOnboarded
from keyboards.menus import ONBOARDING_HINT, main_menu_keyboard
from services.gemini_service import GeminiError, generate_resume
from utils.helpers import split_message, truncate

logger = logging.getLogger(__name__)
router = Router(name="resume")


@router.message(Command("resume"), IsOnboarded())
@router.message(F.text == "📄 Резюме", IsOnboarded())
async def cmd_resume(message: Message) -> None:
    profile = await db.get_profile(message.from_user.id)
    stats = await db.get_lesson_stats(message.from_user.id)
    projects = await db.get_user_projects(message.from_user.id)

    if stats["lessons_completed"] == 0:
        await message.answer(
            "Пока маловато данных для резюме — пройдите хотя бы несколько уроков (/lesson). "
            "Но давайте всё равно попробуем составить черновик!"
        )

    await message.answer("Составляю резюме и сопроводительное письмо... 📄")

    try:
        resume_text = await generate_resume(
            user_id=message.from_user.id,
            name=profile["name"],
            language=profile["language"],
            level=profile["level"],
            goal=profile["goal"],
            projects=projects,
            lessons_completed=stats["lessons_completed"],
        )
    except GeminiError as exc:
        await message.answer(f"⚠️ {exc}")
        return

    chunks = split_message(resume_text)
    for i, chunk in enumerate(chunks):
        markup = main_menu_keyboard() if i == len(chunks) - 1 else None
        await message.answer(truncate(chunk, 3900), reply_markup=markup)


@router.message(Command("resume"))
@router.message(F.text == "📄 Резюме")
async def cmd_resume_not_onboarded(message: Message) -> None:
    await message.answer(ONBOARDING_HINT)
