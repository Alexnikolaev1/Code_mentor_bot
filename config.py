# config.py
"""
Центральный конфигурационный модуль.
Все переменные окружения читаются один раз при импорте.
"""

import logging
import os
from pathlib import Path

from dotenv import load_dotenv

# Загружаем .env из корня проекта (локальная разработка)
load_dotenv(Path(__file__).resolve().parent / ".env")

# ==========================
# Telegram
# ==========================
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")

# ==========================
# Webhook (Railway)
# ==========================
WEBHOOK_HOST = os.getenv("WEBHOOK_HOST", "").rstrip("/")
WEBHOOK_PATH = f"/webhook/{TELEGRAM_BOT_TOKEN}"
WEBHOOK_URL = f"{WEBHOOK_HOST}{WEBHOOK_PATH}" if WEBHOOK_HOST else ""

PORT = int(os.getenv("PORT", "8080"))
WEBAPP_HOST = "0.0.0.0"
USE_WEBHOOK = bool(WEBHOOK_HOST)

# ==========================
# Gemini
# ==========================
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
GEMINI_URL = (
    f"https://generativelanguage.googleapis.com/v1beta/models/"
    f"{GEMINI_MODEL}:generateContent?key={GEMINI_API_KEY}"
)

# ==========================
# Groq (Whisper)
# ==========================
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_WHISPER_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
GROQ_WHISPER_MODEL = "whisper-large-v3"

# ==========================
# Edge TTS
# ==========================
TTS_VOICE = os.getenv("TTS_VOICE", "ru-RU-DmitryNeural")

# ==========================
# База данных
# ==========================
DB_PATH = os.getenv("DB_PATH", "codementor.db")

# ==========================
# Rate limiting
# ==========================
GEMINI_RATE_PER_USER_PER_MIN = int(os.getenv("GEMINI_RATE_PER_USER_PER_MIN", "5"))
GEMINI_RATE_GLOBAL_PER_MIN = int(os.getenv("GEMINI_RATE_GLOBAL_PER_MIN", "14"))

# ==========================
# Кэширование
# ==========================
CACHE_TTL_HOURS = int(os.getenv("CACHE_TTL_HOURS", "24"))

# ==========================
# Прочее
# ==========================
DEFAULT_TIMEZONE = os.getenv("DEFAULT_TIMEZONE", "Europe/Moscow")
DEFAULT_DAILY_MINUTES = 10
DEFAULT_REMINDER_TIME = "19:00"

DISCLAIMER = (
    "🤖 <b>CODE MENTOR AI</b> — ваш виртуальный наставник по программированию.\n\n"
    "Бот не гарантирует трудоустройство, но даёт системные знания, практику "
    "и обратную связь по коду. Регулярность занятий — ключ к успеху.\n\n"
    "Продолжая пользоваться ботом, вы соглашаетесь с тем, что все рекомендации "
    "носят обучающий характер."
)

LOG_LEVEL = getattr(logging, os.getenv("LOG_LEVEL", "INFO").upper(), logging.INFO)

# ==========================
# Администраторы (Telegram user_id через запятую)
# ==========================
ADMIN_IDS: frozenset[int] = frozenset(
    int(x.strip())
    for x in os.getenv("ADMIN_IDS", "").split(",")
    if x.strip().isdigit()
)
