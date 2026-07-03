# services/tts.py
"""
Озвучка текста через edge-tts (бесплатный сервис Microsoft, ключ не нужен).
Генерирует mp3-файл во временную директорию, который затем отправляется
пользователю через bot.send_audio(...).
"""

import logging
import os
import tempfile
import uuid

import edge_tts

from config import TTS_VOICE

logger = logging.getLogger(__name__)


class TTSError(Exception):
    """Ошибка синтеза речи."""


async def synthesize_speech(text: str) -> str:
    """
    Генерирует mp3-файл с озвучкой текста и возвращает путь к нему.
    Вызывающий код отвечает за удаление файла после отправки.
    """
    if not text.strip():
        raise TTSError("Пустой текст для озвучки.")

    # Ограничиваем длину, чтобы не генерировать слишком длинные аудио
    text = text[:2000]

    tmp_path = os.path.join(tempfile.gettempdir(), f"tts_{uuid.uuid4().hex}.mp3")

    try:
        communicate = edge_tts.Communicate(text, voice=TTS_VOICE)
        await communicate.save(tmp_path)
        return tmp_path
    except Exception as exc:  # edge_tts может кидать разные исключения сети
        logger.error("Ошибка синтеза речи edge-tts: %s", exc)
        raise TTSError("Не удалось озвучить текст. Попробуйте позже.")


def cleanup_audio(path: str) -> None:
    """Удаляет временный аудиофайл после отправки."""
    try:
        if path and os.path.exists(path):
            os.remove(path)
    except OSError as exc:
        logger.warning("Не удалось удалить временный файл %s: %s", path, exc)
