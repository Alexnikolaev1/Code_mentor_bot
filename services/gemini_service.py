# services/gemini_service.py
"""Обёртка над Google Gemini API с rate limiting, кэшированием и shared HTTP-сессией."""

import asyncio
import logging

from config import GEMINI_API_KEY, GEMINI_URL
from models.schemas import LessonContent, Roadmap, SolutionResult
from services.http_session import get_session
from utils.cache import get_cached, set_cached
from utils.helpers import extract_json
from utils.rate_limiter import gemini_rate_limiter
from utils.roadmaps import get_fallback_roadmap

logger = logging.getLogger(__name__)


class GeminiError(Exception):
    """Ошибка при обращении к Gemini (включая превышение лимита)."""


async def _call_gemini(user_id: int, prompt: str, temperature: float = 0.7) -> str:
    if not GEMINI_API_KEY:
        raise GeminiError("AI-сервис не настроен (не задан GEMINI_API_KEY).")

    if not gemini_rate_limiter.allow(user_id):
        wait_s = gemini_rate_limiter.seconds_until_free(user_id)
        raise GeminiError(
            f"Превышен лимит запросов к AI. Подождите примерно {wait_s} сек. и попробуйте снова."
        )

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": 2048,
        },
    }

    try:
        session = await get_session()
        async with session.post(GEMINI_URL, json=payload, timeout=30) as resp:
            data = await resp.json()
            if resp.status != 200:
                logger.error("Gemini API вернул ошибку %s: %s", resp.status, data)
                raise GeminiError(
                    "AI-сервис временно недоступен. Попробуйте, пожалуйста, чуть позже."
                )
            try:
                text = data["candidates"][0]["content"]["parts"][0]["text"]
            except (KeyError, IndexError) as exc:
                logger.error("Неожиданный формат ответа Gemini: %s (%s)", data, exc)
                raise GeminiError("Не удалось разобрать ответ AI. Попробуйте ещё раз.")
            gemini_rate_limiter.register(user_id)
            return text
    except asyncio.TimeoutError:
        raise GeminiError("AI-сервис не ответил вовремя. Попробуйте, пожалуйста, ещё раз.")
    except GeminiError:
        raise
    except Exception as exc:
        logger.error("Сетевая ошибка при обращении к Gemini: %s", exc)
        raise GeminiError("Проблема с сетью при обращении к AI. Попробуйте позже.")


async def generate_roadmap(user_id: int, language: str, level: str, goal: str) -> dict:
    prompt = f"""Ты — опытный преподаватель программирования. Составь дорожную карту обучения
на 3 месяца (12 недель) для ученика.

Язык: {language}
Уровень: {level}
Цель: {goal}

Ответь СТРОГО в формате JSON без пояснений и без markdown-ограждений, по схеме:
{{
  "weeks": [
    {{"week": 1, "topics": ["тема1", "тема2"], "subtopics": ["подтема1", "подтема2"]}},
    ...
  ]
}}
Всего должно быть 12 объектов в массиве weeks, темы должны идти от простого к сложному,
последние недели должны включать подготовку проекта для портфолио и подготовку к собеседованиям."""

    raw = await _call_gemini(user_id, prompt, temperature=0.5)
    parsed = extract_json(raw)
    if parsed and "weeks" in parsed:
        try:
            return Roadmap.model_validate(parsed).model_dump()
        except Exception:
            pass
    logger.warning("Roadmap не распарсился, использую fallback для user_id=%s", user_id)
    return get_fallback_roadmap(language, level)


async def generate_lesson(user_id: int, topic: str, level: str, language: str) -> dict:
    cache_key_parts = ("lesson", topic, level, language)
    cached = await get_cached(*cache_key_parts)
    if cached:
        parsed = extract_json(cached)
        if parsed:
            return parsed

    prompt = f"""Сгенерируй микро-урок по теме "{topic}" для уровня "{level}" на языке {language}.
Включи 2 абзаца теории с примером кода и 1 практическое задание, которое можно решить за 5-7 минут.
НЕ давай готовое решение задания, только условие.

Ответь СТРОГО в формате JSON без markdown-ограждений:
{{
  "theory": "текст теории с примером кода",
  "task": "формулировка практического задания"
}}"""

    raw = await _call_gemini(user_id, prompt, temperature=0.8)
    parsed = extract_json(raw)
    if parsed and "task" in parsed:
        try:
            lesson = LessonContent.model_validate(parsed).model_dump()
            await set_cached(raw, *cache_key_parts)
            return lesson
        except Exception:
            pass
    return {
        "theory": f"Сегодня разбираем тему: {topic}.",
        "task": f"Напишите небольшой пример кода на {language}, иллюстрирующий тему «{topic}».",
    }


async def check_solution(
    user_id: int, topic: str, task: str, user_code: str, language: str, level: str
) -> dict:
    prompt = f"""Ты — доброжелательный ментор по программированию. Ученик уровня "{level}"
получил задание по теме "{topic}" на языке {language}:

Задание: {task}

Решение ученика:
```
{user_code}
```

Проверь решение. Если есть ошибки — объясни, ГДЕ ошибка и ПОЧЕМУ, но не пиши готовый
исправленный код целиком, дай подсказку, чтобы ученик доработал сам.
Если решение верное — похвали и предложи, как его можно улучшить.

Ответь СТРОГО в формате JSON без markdown-ограждений:
{{
  "correct": true/false,
  "feedback": "текст обратной связи на русском",
  "score": число от 0 до 10
}}"""

    raw = await _call_gemini(user_id, prompt, temperature=0.4)
    parsed = extract_json(raw)
    if parsed and "feedback" in parsed:
        try:
            return SolutionResult.model_validate(parsed).model_dump()
        except Exception:
            pass
    return {
        "correct": False,
        "feedback": raw.strip() or "Не удалось проверить решение, попробуйте ещё раз.",
        "score": 0,
    }


async def review_code(user_id: int, code: str, question: str, language: str) -> str:
    prompt = f"""Ты — senior-разработчик и ментор. Ученик прислал код на языке {language}
с вопросом: "{question or 'Проверь, пожалуйста, код и дай рекомендации'}"

Код:
```
{code}
```

Объясни найденные ошибки (если есть) и почему они возникли, предложи улучшения и
best practices. Отвечай по-человечески, дружелюбно, структурированно, на русском языке.
Не переписывай весь код за ученика — давай объяснения и подсказки."""

    return await _call_gemini(user_id, prompt, temperature=0.5)


async def generate_project_idea(user_id: int, level: str, language: str, topics_done: str) -> dict:
    prompt = f"""Придумай идею pet-проекта для портфолио ученика уровня "{level}",
изучающего {language}. Ученик уже прошёл темы: {topics_done or 'начальные основы'}.

Проект должен быть выполним за 1-2 недели и хорошо смотреться в портфолио для трудоустройства.

Ответь СТРОГО в формате JSON без markdown-ограждений:
{{
  "title": "название проекта",
  "description": "подробное описание задачи, требований и функций проекта (5-8 предложений)"
}}"""

    raw = await _call_gemini(user_id, prompt, temperature=0.9)
    idea = extract_json(raw)
    if not idea or "title" not in idea:
        idea = {"title": "Мини-проект", "description": raw.strip()}
    return idea


async def review_project_snippet(user_id: int, project_title: str, description: str, code: str) -> str:
    prompt = f"""Ученик работает над pet-проектом "{project_title}".
Описание проекта: {description}

Он прислал часть кода на проверку:
```
{code}
```

Дай развёрнутый разбор: что сделано хорошо, какие есть проблемы, что стоит доработать дальше.
Отвечай на русском, по-менторски, конкретно."""

    return await _call_gemini(user_id, prompt, temperature=0.5)


async def generate_interview_questions(user_id: int, level: str, language: str) -> list[str]:
    prompt = f"""Составь список из 5 вопросов для технического собеседования junior-разработчика
уровня "{level}" на {language}. Включи: 1 вопрос по основам языка, 1 по структурам данных,
1 по алгоритмам, 1 практическое задание "напишите функцию, которая...",
1 общий вопрос о процессе разработки.

Ответь СТРОГО в формате JSON-массива строк без markdown-ограждений:
["вопрос1", "вопрос2", "вопрос3", "вопрос4", "вопрос5"]"""

    raw = await _call_gemini(user_id, prompt, temperature=0.7)
    questions = extract_json(raw)
    if not isinstance(questions, list) or not questions:
        questions = [
            "Расскажите про основные типы данных в языке.",
            "Как устроен список (list) изнутри и чем отличается от массива?",
            "Что такое сложность алгоритма O(n)? Приведите пример.",
            "Напишите функцию, которая находит максимум в списке чисел.",
            "Как вы тестируете свой код перед сдачей задачи?",
        ]
    return questions[:5]


async def evaluate_interview_answer(user_id: int, question: str, answer: str) -> str:
    prompt = f"""Ты — интервьюер на техническом собеседовании junior-разработчика.
Вопрос: {question}
Ответ кандидата: {answer}

Кратко (2-3 предложения) прокомментируй ответ: что верно, чего не хватает."""
    return await _call_gemini(user_id, prompt, temperature=0.5)


async def summarize_interview(user_id: int, questions: list[str], answers: list[str]) -> dict:
    qa_text = "\n".join(f"Q: {q}\nA: {a}" for q, a in zip(questions, answers))
    prompt = f"""Вот протокол mock-собеседования junior-разработчика:

{qa_text}

Дай итоговую оценку по шкале от 0 до 100 и краткие рекомендации по улучшению (3-5 пунктов).

Ответь СТРОГО в формате JSON без markdown-ограждений:
{{
  "score": число от 0 до 100,
  "summary": "текст с рекомендациями на русском"
}}"""

    raw = await _call_gemini(user_id, prompt, temperature=0.4)
    result = extract_json(raw)
    if not result or "summary" not in result:
        result = {"score": 50, "summary": raw.strip() or "Собеседование завершено."}
    return result


async def generate_resume(
    user_id: int,
    name: str,
    language: str,
    level: str,
    goal: str,
    projects: list[dict],
    lessons_completed: int,
) -> str:
    projects_text = "\n".join(
        f"- {p['title']}: {p['description']}" for p in projects
    ) or "пока нет завершённых проектов"

    prompt = f"""Составь резюме и короткое сопроводительное письмо для соискателя на позицию
junior-разработчика ({language}), на русском И английском языках.

Имя: {name}
Уровень: {level}
Цель: {goal}
Пройдено уроков/задач: {lessons_completed}
Проекты в портфолио:
{projects_text}

Структура ответа:
1) Резюме на русском
2) Сопроводительное письмо на русском
3) Resume in English
4) Cover letter in English

Пиши профессионально, конкретно, без воды."""

    return await _call_gemini(user_id, prompt, temperature=0.6)
