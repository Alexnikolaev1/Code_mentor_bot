"""Загрузка fallback-дорожных карт из data/roadmaps.json."""

import json
import logging
from functools import lru_cache
from pathlib import Path

logger = logging.getLogger(__name__)

ROADMAPS_PATH = Path(__file__).resolve().parent.parent / "data" / "roadmaps.json"


@lru_cache(maxsize=1)
def _load_roadmaps_file() -> dict:
    try:
        with ROADMAPS_PATH.open(encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Не удалось загрузить roadmaps.json: %s", exc)
        return {}


def get_fallback_roadmap(language: str, level: str) -> dict:
    """Возвращает статическую дорожную карту или универсальную заглушку."""
    data = _load_roadmaps_file()
    lang_key = language.lower().split()[0]
    keys = [
        f"{lang_key}_{level}_fallback",
        f"{lang_key}_beginner_fallback",
        "python_beginner_fallback",
    ]
    for key in keys:
        if key in data:
            return data[key]

    return {
        "weeks": [
            {"week": i, "topics": [f"Тема недели {i}"], "subtopics": []}
            for i in range(1, 13)
        ]
    }
