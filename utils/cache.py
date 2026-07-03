# utils/cache.py
"""
Простой кэш поверх таблицы `cache` в SQLite.
Используется, чтобы не дёргать Gemini повторно для одинаковых запросов
(например, одна и та же тема + уровень уже генерировались сегодня).
"""

import hashlib
from datetime import datetime, timedelta, timezone

from config import CACHE_TTL_HOURS
from database import cache_get, cache_set


def make_cache_key(*parts: str) -> str:
    """Строит стабильный ключ кэша из набора строк (например, тема+уровень+язык)."""
    raw = "|".join(parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


async def get_cached(*parts: str) -> str | None:
    key = make_cache_key(*parts)
    return await cache_get(key)


async def set_cached(data: str, *parts: str, ttl_hours: int = CACHE_TTL_HOURS) -> None:
    key = make_cache_key(*parts)
    expires_at = datetime.now(timezone.utc) + timedelta(hours=ttl_hours)
    await cache_set(key, data, expires_at)
