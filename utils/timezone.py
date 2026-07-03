"""Утилиты для работы с часовыми поясами пользователей."""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from config import DEFAULT_TIMEZONE


def get_zone(tz_name: str | None) -> ZoneInfo:
    name = (tz_name or DEFAULT_TIMEZONE).strip()
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError:
        return ZoneInfo(DEFAULT_TIMEZONE)


def local_time_str(tz_name: str | None, fmt: str = "%H:%M") -> str:
    """Текущее локальное время пользователя в формате ЧЧ:ММ."""
    return datetime.now(get_zone(tz_name)).strftime(fmt)


def today_local(tz_name: str | None):
    """Сегодняшняя дата в часовом поясе пользователя."""
    return datetime.now(get_zone(tz_name)).date()


def is_valid_time(value: str) -> bool:
    if ":" not in value:
        return False
    parts = value.split(":")
    if len(parts) != 2:
        return False
    hours, minutes = parts
    if not (hours.isdigit() and minutes.isdigit()):
        return False
    h, m = int(hours), int(minutes)
    return 0 <= h <= 23 and 0 <= m <= 59
