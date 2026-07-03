# utils/helpers.py
"""Общие вспомогательные функции: парсинг JSON, форматирование, разбивка сообщений."""

import json
import logging
import re

logger = logging.getLogger(__name__)


def extract_json(text: str) -> dict | list | None:
    """Извлекает первый валидный JSON из ответа Gemini."""
    if not text:
        return None

    cleaned = re.sub(r"```json|```", "", text).strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    match = re.search(r"(\{.*\}|\[.*\])", cleaned, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError as exc:
            logger.warning("Не удалось распарсить JSON от Gemini: %s", exc)
    return None


def format_roadmap_progress(roadmap: dict, current_topic: str | None) -> str:
    if not roadmap or "weeks" not in roadmap:
        return "Дорожная карта ещё не сгенерирована."

    lines = []
    for week in roadmap.get("weeks", []):
        week_num = week.get("week", "?")
        topics = week.get("topics", [])
        topics_str = ", ".join(topics) if isinstance(topics, list) else str(topics)
        marker = "▶️" if current_topic and current_topic in topics_str else "  "
        lines.append(f"{marker} Неделя {week_num}: {topics_str}")

    return "\n".join(lines)


def exp_to_level(exp: int) -> str:
    if exp < 50:
        return "🌱 Новичок"
    if exp < 150:
        return "🔧 Практикант"
    if exp < 400:
        return "⚙️ Уверенный кодер"
    if exp < 800:
        return "🚀 Продвинутый"
    return "🏆 Мастер"


def truncate(text: str, limit: int = 4000) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 20] + "\n\n...(сообщение обрезано)"


def split_message(text: str, chunk_size: int = 3800) -> list[str]:
    """Разбивает длинный текст на части для Telegram (лимит 4096 символов)."""
    if len(text) <= chunk_size:
        return [text]
    chunks: list[str] = []
    while text:
        if len(text) <= chunk_size:
            chunks.append(text)
            break
        split_at = text.rfind("\n", 0, chunk_size)
        if split_at < chunk_size // 2:
            split_at = chunk_size
        chunks.append(text[:split_at])
        text = text[split_at:].lstrip("\n")
    return chunks


def next_roadmap_topic(roadmap: dict, current_topic: str) -> str:
    """Возвращает следующую тему в дорожной карте."""
    all_topics: list[str] = []
    for week in roadmap.get("weeks", []):
        topics = week.get("topics", [])
        if isinstance(topics, list):
            all_topics.extend(topics)
        else:
            all_topics.append(str(topics))

    if not all_topics:
        return current_topic

    if current_topic in all_topics:
        idx = all_topics.index(current_topic)
        if idx + 1 < len(all_topics):
            return all_topics[idx + 1]
        return all_topics[-1]
    return all_topics[0]
