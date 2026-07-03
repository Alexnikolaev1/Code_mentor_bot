# handlers/projects.py
"""Проекты для портфолио: /project, /project_new."""

import logging

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

import database as db
from filters.onboarded import IsOnboarded
from keyboards.menus import ONBOARDING_HINT, main_menu_keyboard
from services.gemini_service import GeminiError, generate_project_idea, review_project_snippet
from states.states import ProjectState
from utils.helpers import truncate

logger = logging.getLogger(__name__)
router = Router(name="projects")


@router.message(Command("project"), IsOnboarded())
@router.message(F.text == "📁 Проект", IsOnboarded())
async def cmd_project(message: Message, state: FSMContext) -> None:
    profile = await db.get_profile(message.from_user.id)
    active = await db.get_active_project(message.from_user.id)
    if active:
        await message.answer(
            f"У вас уже есть активный проект: <b>{active['title']}</b>\n\n{active['description']}\n\n"
            "Пришлите часть кода на проверку, или напишите /project_new, чтобы начать новый проект."
        )
        await state.set_state(ProjectState.waiting_snippet)
        await state.update_data(
            project_id=active["id"], title=active["title"], description=active["description"]
        )
        return

    await _generate_new_project(message, state, profile)


@router.message(Command("project"))
@router.message(F.text == "📁 Проект")
async def cmd_project_not_onboarded(message: Message) -> None:
    await message.answer(ONBOARDING_HINT)


@router.message(Command("project_new"), IsOnboarded())
async def cmd_project_new(message: Message, state: FSMContext) -> None:
    profile = await db.get_profile(message.from_user.id)
    active = await db.get_active_project(message.from_user.id)
    if active:
        await db.update_project(active["id"], status="completed")
    await _generate_new_project(message, state, profile)


async def _generate_new_project(message: Message, state: FSMContext, profile: dict) -> None:
    await message.answer("Придумываю для вас проект для портфолио... 💡")

    try:
        idea = await generate_project_idea(
            user_id=message.from_user.id,
            level=profile["level"],
            language=profile["language"],
            topics_done=profile.get("current_topic", ""),
        )
    except GeminiError as exc:
        await message.answer(f"⚠️ {exc}")
        return

    project_id = await db.create_project(message.from_user.id, idea["title"], idea["description"])

    await message.answer(
        f"📁 <b>Новый проект:</b> {idea['title']}\n\n{idea['description']}\n\n"
        "Когда будете готовы — присылайте части кода на проверку прямо сюда.",
        reply_markup=main_menu_keyboard(),
    )
    await state.update_data(
        project_id=project_id, title=idea["title"], description=idea["description"]
    )
    await state.set_state(ProjectState.waiting_snippet)


@router.message(ProjectState.waiting_snippet)
async def process_snippet(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await message.answer("Смотрю код проекта... 🔍")

    try:
        feedback = await review_project_snippet(
            user_id=message.from_user.id,
            project_title=data["title"],
            description=data["description"],
            code=message.text or "",
        )
    except GeminiError as exc:
        await message.answer(f"⚠️ {exc}")
        return

    await db.update_project(data["project_id"], feedback=feedback)
    await message.answer(
        truncate(feedback)
        + "\n\nМожете продолжать присылать код, или напишите /project_new для нового проекта.",
        reply_markup=main_menu_keyboard(),
    )
