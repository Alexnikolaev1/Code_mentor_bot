# handlers/interview.py
"""Mock-собеседование: /interview, ответы текстом или голосом."""

import io
import logging

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

import database as db
from filters.onboarded import IsOnboarded
from keyboards.menus import ONBOARDING_HINT, main_menu_keyboard
from services.gemini_service import (
    GeminiError,
    evaluate_interview_answer,
    generate_interview_questions,
    summarize_interview,
)
from services.groq_service import GroqError, transcribe_voice
from states.states import InterviewState
from utils.helpers import truncate

logger = logging.getLogger(__name__)
router = Router(name="interview")


@router.message(Command("interview"), IsOnboarded())
@router.message(F.text == "🎤 Собеседование", IsOnboarded())
async def cmd_interview(message: Message, state: FSMContext) -> None:
    profile = await db.get_profile(message.from_user.id)
    await message.answer(
        "Начинаем mock-собеседование на позицию junior-разработчика. "
        "Отвечайте текстом или голосовым сообщением. Поехали! 🎤"
    )

    try:
        questions = await generate_interview_questions(
            user_id=message.from_user.id, level=profile["level"], language=profile["language"]
        )
    except GeminiError as exc:
        await message.answer(f"⚠️ {exc}")
        return

    interview_id = await db.create_interview(message.from_user.id, questions)
    await state.set_state(InterviewState.answering)
    await state.update_data(
        interview_id=interview_id,
        questions=questions,
        answers=[],
        current_index=0,
    )
    await message.answer(f"❓ Вопрос 1/{len(questions)}:\n\n{questions[0]}")


@router.message(Command("interview"))
@router.message(F.text == "🎤 Собеседование")
async def cmd_interview_not_onboarded(message: Message) -> None:
    await message.answer(ONBOARDING_HINT)


@router.message(InterviewState.answering, F.voice)
async def process_voice_answer(message: Message, state: FSMContext) -> None:
    try:
        file = await message.bot.get_file(message.voice.file_id)
        buffer = io.BytesIO()
        await message.bot.download_file(file.file_path, destination=buffer)
        text = await transcribe_voice(buffer.getvalue(), filename="voice.ogg")
    except GroqError as exc:
        await message.answer(f"⚠️ {exc} Попробуйте, пожалуйста, ответить текстом.")
        return

    if not text:
        await message.answer("Не удалось распознать голос, попробуйте ещё раз или ответьте текстом.")
        return

    await message.answer(f"🗣 Распознано: <i>{text}</i>")
    await _handle_answer(message, state, text)


@router.message(InterviewState.answering, F.text)
async def process_text_answer(message: Message, state: FSMContext) -> None:
    await _handle_answer(message, state, message.text)


async def _handle_answer(message: Message, state: FSMContext, answer_text: str) -> None:
    data = await state.get_data()
    questions = data["questions"]
    answers = data["answers"]
    idx = data["current_index"]

    answers.append(answer_text)
    await db.append_interview_answer(data["interview_id"], answer_text)

    try:
        comment = await evaluate_interview_answer(
            user_id=message.from_user.id, question=questions[idx], answer=answer_text
        )
        await message.answer(f"💬 {truncate(comment, 500)}")
    except GeminiError as exc:
        logger.warning("Не удалось прокомментировать ответ: %s", exc)

    next_idx = idx + 1
    if next_idx >= len(questions):
        await _finish_interview(message, state, questions, answers, data["interview_id"])
        return

    await state.update_data(answers=answers, current_index=next_idx)
    await message.answer(f"❓ Вопрос {next_idx + 1}/{len(questions)}:\n\n{questions[next_idx]}")


async def _finish_interview(
    message: Message,
    state: FSMContext,
    questions: list[str],
    answers: list[str],
    interview_id: int,
) -> None:
    await message.answer("Подвожу итоги собеседования... 📊")

    try:
        result = await summarize_interview(message.from_user.id, questions, answers)
    except GeminiError as exc:
        await state.clear()
        await message.answer(f"⚠️ {exc}", reply_markup=main_menu_keyboard())
        return

    score = int(result.get("score", 0) or 0)
    summary = result.get("summary", "")

    await db.finish_interview(interview_id, score)
    await state.clear()

    await message.answer(
        f"🏁 <b>Собеседование завершено!</b>\n\nОценка: <b>{score}/100</b>\n\n{truncate(summary)}",
        reply_markup=main_menu_keyboard(),
    )
