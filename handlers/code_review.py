# handlers/code_review.py
"""Свободный code review: /review или кнопка «💻 Задать код»."""

import logging

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

import database as db
from filters.onboarded import IsOnboarded
from keyboards.menus import ONBOARDING_HINT, main_menu_keyboard
from services.gemini_service import GeminiError, review_code
from states.states import ReviewState
from utils.helpers import truncate

logger = logging.getLogger(__name__)
router = Router(name="code_review")


@router.message(Command("review"), IsOnboarded())
@router.message(F.text == "💻 Задать код", IsOnboarded())
async def cmd_review(message: Message, state: FSMContext) -> None:
    await message.answer(
        "Пришлите код и (по желанию) вопрос к нему одним сообщением.\n"
        "Можно обернуть код в <code>```...```</code> — я разберу ошибки и дам рекомендации."
    )
    await state.set_state(ReviewState.waiting_code)


@router.message(Command("review"))
@router.message(F.text == "💻 Задать код")
async def cmd_review_not_onboarded(message: Message) -> None:
    await message.answer(ONBOARDING_HINT)


@router.message(ReviewState.waiting_code)
async def process_code(message: Message, state: FSMContext) -> None:
    profile = await db.get_profile(message.from_user.id)
    await message.answer("Анализирую код... 🧠")

    text = message.text or ""
    if "```" in text:
        parts = text.split("```")
        code = parts[1] if len(parts) > 1 else text
        question = (parts[0] + (parts[2] if len(parts) > 2 else "")).strip()
    else:
        code = text
        question = ""

    try:
        feedback = await review_code(
            user_id=message.from_user.id,
            code=code,
            question=question,
            language=profile["language"],
        )
    except GeminiError as exc:
        await message.answer(f"⚠️ {exc}")
        return

    await state.clear()
    await message.answer(truncate(feedback), reply_markup=main_menu_keyboard())
