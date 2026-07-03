# handlers/daily.py
"""Ежедневный урок, проверка решений (текст/голос), озвучка /voice."""

import io
import logging
from datetime import datetime, timedelta

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import BaseStorage, StorageKey
from aiogram.types import FSInputFile, Message

import database as db
from filters.onboarded import IsOnboarded
from keyboards.menus import ONBOARDING_HINT, main_menu_keyboard
from models.schemas import SolutionResult
from services.gemini_service import GeminiError, check_solution, generate_lesson
from services.groq_service import GroqError, transcribe_voice
from services.tts import TTSError, cleanup_audio, synthesize_speech
from states.states import LessonState
from utils.helpers import exp_to_level, next_roadmap_topic, truncate
from utils.timezone import today_local

logger = logging.getLogger(__name__)
router = Router(name="daily")


async def _set_lesson_fsm(
    bot: Bot,
    user_id: int,
    chat_id: int,
    topic: str,
    task: str,
    theory: str,
    *,
    state: FSMContext | None = None,
    storage: BaseStorage | None = None,
) -> None:
    lesson_data = {"topic": topic, "task": task, "theory": theory}
    if state is not None:
        await state.update_data(**lesson_data)
        await state.set_state(LessonState.waiting_solution)
    elif storage is not None:
        key = StorageKey(bot_id=bot.id, chat_id=chat_id, user_id=user_id)
        await storage.set_data(key, lesson_data)
        await storage.set_state(key, LessonState.waiting_solution)


async def _send_lesson(
    bot: Bot,
    user_id: int,
    chat_id: int,
    *,
    state: FSMContext | None = None,
    storage: BaseStorage | None = None,
) -> None:
    profile = await db.get_profile(user_id)
    if not profile or not profile.get("onboarded"):
        await bot.send_message(chat_id, ONBOARDING_HINT)
        return

    topic = profile.get("current_topic") or "Введение в программирование"

    try:
        lesson = await generate_lesson(
            user_id=user_id, topic=topic, level=profile["level"], language=profile["language"]
        )
    except GeminiError as exc:
        await bot.send_message(chat_id, f"⚠️ {exc}")
        return

    theory = lesson.get("theory", "")
    task = lesson.get("task", "")
    await db.update_profile(user_id, current_task=task)

    text = (
        f"📖 <b>Тема:</b> {topic}\n\n"
        f"{theory}\n\n"
        f"📝 <b>Задание</b> (5-7 минут):\n{task}\n\n"
        "Пришлите решение текстом или голосовым сообщением."
    )
    await bot.send_message(chat_id, truncate(text))
    await _set_lesson_fsm(bot, user_id, chat_id, topic, task, theory, state=state, storage=storage)


@router.message(Command("lesson"), IsOnboarded())
@router.message(F.text == "📖 Урок", IsOnboarded())
async def cmd_lesson(message: Message, state: FSMContext) -> None:
    await _send_lesson(message.bot, message.from_user.id, message.chat.id, state=state)


@router.message(Command("lesson"))
@router.message(F.text == "📖 Урок")
async def cmd_lesson_not_onboarded(message: Message) -> None:
    await message.answer(ONBOARDING_HINT)


async def send_daily_lesson_to_user(
    bot: Bot, user_id: int, chat_id: int, storage: BaseStorage
) -> None:
    await _send_lesson(bot, user_id, chat_id, storage=storage)


@router.message(Command("voice"), IsOnboarded())
async def cmd_voice(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    theory = data.get("theory")
    if not theory:
        await message.answer("Сначала получите урок через /lesson, потом можно будет его озвучить.")
        return

    await message.answer("Готовлю аудио... 🔊")
    audio_path = None
    try:
        audio_path = await synthesize_speech(theory)
        await message.answer_audio(FSInputFile(audio_path, filename="lesson.mp3"), title="Озвучка урока")
    except TTSError as exc:
        await message.answer(f"⚠️ {exc}")
    finally:
        if audio_path:
            cleanup_audio(audio_path)


async def _process_solution(
    message: Message,
    state: FSMContext,
    solution_text: str,
    topic: str,
    task: str,
) -> None:
    profile = await db.get_profile(message.from_user.id)
    await message.answer("Проверяю ваше решение... 🔍")

    try:
        result = await check_solution(
            user_id=message.from_user.id,
            topic=topic,
            task=task,
            user_code=solution_text,
            language=profile["language"],
            level=profile["level"],
        )
    except GeminiError as exc:
        await message.answer(f"⚠️ {exc}")
        return

    parsed = SolutionResult.model_validate(result)
    await db.log_lesson(
        user_id=message.from_user.id,
        topic=topic,
        task=task,
        user_code=solution_text,
        feedback=parsed.feedback,
        score=parsed.score,
    )

    new_exp = profile["exp"] + parsed.score
    streak, last_date_str = _update_streak(profile)

    updates: dict = {
        "exp": new_exp,
        "streak": streak,
        "last_lesson_date": last_date_str,
        "current_task": None,
    }
    if parsed.correct:
        roadmap = await db.get_roadmap(message.from_user.id) or {}
        updates["current_topic"] = next_roadmap_topic(roadmap, topic)

    await db.update_profile(message.from_user.id, **updates)
    await state.clear()

    emoji = "✅" if parsed.correct else "🤔"
    await message.answer(
        f"{emoji} {truncate(parsed.feedback)}\n\n"
        f"➕ Баллы за урок: {parsed.score}\n"
        f"🔥 Стрик: {streak} дней подряд\n"
        f"📈 Ваш уровень: {exp_to_level(new_exp)} ({new_exp} exp)",
        reply_markup=main_menu_keyboard(),
    )


@router.message(LessonState.waiting_solution, F.text)
async def process_text_solution(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await _process_solution(
        message, state, message.text or "", data.get("topic", ""), data.get("task", "")
    )


@router.message(LessonState.waiting_solution, F.voice)
async def process_voice_solution(message: Message, state: FSMContext) -> None:
    try:
        file = await message.bot.get_file(message.voice.file_id)
        buffer = io.BytesIO()
        await message.bot.download_file(file.file_path, destination=buffer)
        text = await transcribe_voice(buffer.getvalue(), filename="voice.ogg")
    except GroqError as exc:
        await message.answer(f"⚠️ {exc} Попробуйте ответить текстом.")
        return

    if not text:
        await message.answer("Не удалось распознать голос. Попробуйте ещё раз или ответьте текстом.")
        return

    await message.answer(f"🗣 Распознано: <i>{text}</i>")
    data = await state.get_data()
    await _process_solution(message, state, text, data.get("topic", ""), data.get("task", ""))


def _update_streak(profile: dict) -> tuple[int, str]:
    tz = profile.get("timezone") or "Europe/Moscow"
    today = today_local(tz)
    today_str = today.isoformat()
    last_date_str = profile.get("last_lesson_date")

    if last_date_str == today_str:
        return profile.get("streak", 0), today_str

    if last_date_str:
        try:
            last_date = datetime.fromisoformat(last_date_str).date()
        except ValueError:
            last_date = None
        if last_date and (today - last_date) == timedelta(days=1):
            return profile.get("streak", 0) + 1, today_str

    return 1, today_str
