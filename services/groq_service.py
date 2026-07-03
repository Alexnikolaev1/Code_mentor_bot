# services/groq_service.py
"""Обёртка над Groq API (Whisper Large v3) для распознавания голосовых сообщений."""

import logging

import aiohttp

from config import GROQ_API_KEY, GROQ_WHISPER_MODEL, GROQ_WHISPER_URL
from services.http_session import get_session

logger = logging.getLogger(__name__)


class GroqError(Exception):
    """Ошибка при распознавании речи."""


async def transcribe_voice(file_bytes: bytes, filename: str = "voice.ogg") -> str:
    if not GROQ_API_KEY:
        raise GroqError("Голосовой ввод временно недоступен (не настроен GROQ_API_KEY).")

    headers = {"Authorization": f"Bearer {GROQ_API_KEY}"}
    form = aiohttp.FormData()
    form.add_field("file", file_bytes, filename=filename, content_type="audio/ogg")
    form.add_field("model", GROQ_WHISPER_MODEL)
    form.add_field("language", "ru")

    try:
        session = await get_session()
        async with session.post(GROQ_WHISPER_URL, data=form, headers=headers, timeout=60) as resp:
            data = await resp.json()
            if resp.status != 200:
                logger.error("Groq Whisper вернул ошибку %s: %s", resp.status, data)
                raise GroqError("Не удалось распознать голосовое сообщение.")
            return data.get("text", "").strip()
    except GroqError:
        raise
    except Exception as exc:
        logger.error("Сетевая ошибка при обращении к Groq: %s", exc)
        raise GroqError("Проблема с сетью при распознавании голоса. Попробуйте текстом.")
