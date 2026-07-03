# database.py
"""
Слой доступа к данным (SQLite через aiosqlite).
Единое соединение на процесс + миграции схемы при старте.
"""

import json
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, AsyncIterator, Optional

import aiosqlite

from config import DB_PATH

logger = logging.getLogger(__name__)

_connection: aiosqlite.Connection | None = None

CREATE_TABLES_SQL = """
CREATE TABLE IF NOT EXISTS user_profiles (
    user_id INTEGER PRIMARY KEY,
    name TEXT,
    language TEXT DEFAULT 'Python',
    level TEXT DEFAULT 'beginner',
    goal TEXT DEFAULT 'employment',
    daily_minutes INTEGER DEFAULT 10,
    reminder_time TEXT DEFAULT '19:00',
    roadmap_json TEXT,
    current_topic TEXT,
    current_task TEXT,
    exp INTEGER DEFAULT 0,
    streak INTEGER DEFAULT 0,
    last_lesson_date TEXT,
    last_nudge_date TEXT,
    timezone TEXT DEFAULT 'Europe/Moscow',
    onboarded INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS lesson_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    date TEXT,
    topic TEXT,
    task TEXT,
    user_code TEXT,
    feedback TEXT,
    score INTEGER,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    title TEXT,
    description TEXT,
    status TEXT DEFAULT 'in_progress',
    code_snippets TEXT,
    feedback TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS interview_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    questions_json TEXT,
    answers_json TEXT,
    score INTEGER,
    status TEXT DEFAULT 'in_progress',
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS cache (
    key TEXT PRIMARY KEY,
    data TEXT,
    expires_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS fsm_storage (
    bot_id INTEGER NOT NULL,
    chat_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    destiny TEXT NOT NULL DEFAULT 'default',
    state TEXT,
    data TEXT DEFAULT '{}',
    PRIMARY KEY (bot_id, chat_id, user_id, destiny)
);
"""

# Миграции для существующих БД (добавление новых колонок/таблиц)
MIGRATIONS = [
    "ALTER TABLE user_profiles ADD COLUMN last_nudge_date TEXT",
    """CREATE TABLE IF NOT EXISTS fsm_storage (
        bot_id INTEGER NOT NULL,
        chat_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        destiny TEXT NOT NULL DEFAULT 'default',
        state TEXT,
        data TEXT DEFAULT '{}',
        PRIMARY KEY (bot_id, chat_id, user_id, destiny)
    )""",
]


async def _get_connection() -> aiosqlite.Connection:
    global _connection
    if _connection is None:
        _connection = await aiosqlite.connect(DB_PATH)
        _connection.row_factory = aiosqlite.Row
        await _connection.execute("PRAGMA journal_mode=WAL")
        await _connection.execute("PRAGMA foreign_keys=ON")
    return _connection


@asynccontextmanager
async def get_db() -> AsyncIterator[aiosqlite.Connection]:
    db = await _get_connection()
    yield db


async def close_db() -> None:
    global _connection
    if _connection is not None:
        await _connection.close()
        _connection = None


async def init_db() -> None:
    async with get_db() as db:
        await db.executescript(CREATE_TABLES_SQL)
        for migration in MIGRATIONS:
            try:
                await db.execute(migration)
            except aiosqlite.OperationalError:
                pass  # колонка уже существует
        await db.commit()
    logger.info("База данных инициализирована: %s", DB_PATH)


# ---------------------------------------------------------------------------
# Профиль пользователя
# ---------------------------------------------------------------------------

async def get_profile(user_id: int) -> Optional[dict[str, Any]]:
    async with get_db() as db:
        cursor = await db.execute(
            "SELECT * FROM user_profiles WHERE user_id = ?", (user_id,)
        )
        row = await cursor.fetchone()
        return dict(row) if row else None


async def create_profile(user_id: int, name: str) -> None:
    async with get_db() as db:
        await db.execute(
            "INSERT OR IGNORE INTO user_profiles (user_id, name) VALUES (?, ?)",
            (user_id, name),
        )
        await db.commit()


async def update_profile(user_id: int, **fields: Any) -> None:
    if not fields:
        return
    columns = ", ".join(f"{key} = ?" for key in fields)
    values = list(fields.values()) + [user_id]
    async with get_db() as db:
        await db.execute(
            f"UPDATE user_profiles SET {columns} WHERE user_id = ?", values
        )
        await db.commit()


async def get_all_profiles() -> list[dict[str, Any]]:
    async with get_db() as db:
        cursor = await db.execute("SELECT * FROM user_profiles WHERE onboarded = 1")
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]


async def set_roadmap(user_id: int, roadmap: dict) -> None:
    await update_profile(user_id, roadmap_json=json.dumps(roadmap, ensure_ascii=False))


async def get_roadmap(user_id: int) -> Optional[dict]:
    profile = await get_profile(user_id)
    if profile and profile.get("roadmap_json"):
        return json.loads(profile["roadmap_json"])
    return None


# ---------------------------------------------------------------------------
# Журнал уроков
# ---------------------------------------------------------------------------

async def log_lesson(
    user_id: int,
    topic: str,
    task: str,
    user_code: Optional[str] = None,
    feedback: Optional[str] = None,
    score: int = 0,
) -> int:
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    async with get_db() as db:
        cursor = await db.execute(
            """INSERT INTO lesson_log (user_id, date, topic, task, user_code, feedback, score)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (user_id, date_str, topic, task, user_code, feedback, score),
        )
        await db.commit()
        return cursor.lastrowid


async def get_lesson_stats(user_id: int) -> dict[str, Any]:
    async with get_db() as db:
        cursor = await db.execute(
            "SELECT COUNT(*), COALESCE(SUM(score), 0) FROM lesson_log WHERE user_id = ?",
            (user_id,),
        )
        count, total_score = await cursor.fetchone()
        return {"lessons_completed": count, "total_score": total_score}


async def get_last_lesson(user_id: int) -> Optional[dict[str, Any]]:
    async with get_db() as db:
        cursor = await db.execute(
            "SELECT * FROM lesson_log WHERE user_id = ? ORDER BY id DESC LIMIT 1",
            (user_id,),
        )
        row = await cursor.fetchone()
        return dict(row) if row else None


# ---------------------------------------------------------------------------
# Проекты
# ---------------------------------------------------------------------------

async def create_project(user_id: int, title: str, description: str) -> int:
    async with get_db() as db:
        cursor = await db.execute(
            """INSERT INTO projects (user_id, title, description, status)
               VALUES (?, ?, ?, 'in_progress')""",
            (user_id, title, description),
        )
        await db.commit()
        return cursor.lastrowid


async def get_active_project(user_id: int) -> Optional[dict[str, Any]]:
    async with get_db() as db:
        cursor = await db.execute(
            """SELECT * FROM projects WHERE user_id = ? AND status = 'in_progress'
               ORDER BY id DESC LIMIT 1""",
            (user_id,),
        )
        row = await cursor.fetchone()
        return dict(row) if row else None


async def update_project(project_id: int, **fields: Any) -> None:
    if not fields:
        return
    columns = ", ".join(f"{key} = ?" for key in fields)
    values = list(fields.values()) + [project_id]
    async with get_db() as db:
        await db.execute(f"UPDATE projects SET {columns} WHERE id = ?", values)
        await db.commit()


async def get_user_projects(user_id: int) -> list[dict[str, Any]]:
    async with get_db() as db:
        cursor = await db.execute(
            "SELECT * FROM projects WHERE user_id = ? ORDER BY id DESC", (user_id,)
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]


# ---------------------------------------------------------------------------
# Mock-собеседования
# ---------------------------------------------------------------------------

async def create_interview(user_id: int, questions: list[str]) -> int:
    async with get_db() as db:
        cursor = await db.execute(
            """INSERT INTO interview_sessions (user_id, questions_json, answers_json, status)
               VALUES (?, ?, '[]', 'in_progress')""",
            (user_id, json.dumps(questions, ensure_ascii=False)),
        )
        await db.commit()
        return cursor.lastrowid


async def get_interview(interview_id: int) -> Optional[dict[str, Any]]:
    async with get_db() as db:
        cursor = await db.execute(
            "SELECT * FROM interview_sessions WHERE id = ?", (interview_id,)
        )
        row = await cursor.fetchone()
        return dict(row) if row else None


async def append_interview_answer(interview_id: int, answer: str) -> None:
    interview = await get_interview(interview_id)
    if not interview:
        return
    answers = json.loads(interview["answers_json"] or "[]")
    answers.append(answer)
    async with get_db() as db:
        await db.execute(
            "UPDATE interview_sessions SET answers_json = ? WHERE id = ?",
            (json.dumps(answers, ensure_ascii=False), interview_id),
        )
        await db.commit()


async def finish_interview(interview_id: int, score: int) -> None:
    async with get_db() as db:
        await db.execute(
            "UPDATE interview_sessions SET status = 'completed', score = ? WHERE id = ?",
            (score, interview_id),
        )
        await db.commit()


# ---------------------------------------------------------------------------
# Кэш
# ---------------------------------------------------------------------------

async def cache_get(key: str) -> Optional[str]:
    async with get_db() as db:
        cursor = await db.execute(
            "SELECT data, expires_at FROM cache WHERE key = ?", (key,)
        )
        row = await cursor.fetchone()
        if not row:
            return None
        data, expires_at = row
        if datetime.fromisoformat(expires_at) < datetime.now(timezone.utc):
            await db.execute("DELETE FROM cache WHERE key = ?", (key,))
            await db.commit()
            return None
        return data


async def cache_set(key: str, data: str, expires_at: datetime) -> None:
    async with get_db() as db:
        await db.execute(
            "INSERT OR REPLACE INTO cache (key, data, expires_at) VALUES (?, ?, ?)",
            (key, data, expires_at.isoformat()),
        )
        await db.commit()


async def cache_purge_expired() -> int:
    """Удаляет все просроченные записи кэша. Возвращает число удалённых."""
    now = datetime.now(timezone.utc).isoformat()
    async with get_db() as db:
        cursor = await db.execute("DELETE FROM cache WHERE expires_at < ?", (now,))
        await db.commit()
        return cursor.rowcount


async def get_bot_stats() -> dict[str, int]:
    """Агрегированная статистика для админ-панели."""
    async with get_db() as db:
        total_users = (await (await db.execute("SELECT COUNT(*) FROM user_profiles")).fetchone())[0]
        onboarded = (await (await db.execute("SELECT COUNT(*) FROM user_profiles WHERE onboarded = 1")).fetchone())[0]
        total_lessons = (await (await db.execute("SELECT COUNT(*) FROM lesson_log")).fetchone())[0]
        total_projects = (await (await db.execute("SELECT COUNT(*) FROM projects")).fetchone())[0]
        total_interviews = (await (await db.execute("SELECT COUNT(*) FROM interview_sessions")).fetchone())[0]
        cache_entries = (await (await db.execute("SELECT COUNT(*) FROM cache")).fetchone())[0]
    return {
        "total_users": total_users,
        "onboarded_users": onboarded,
        "total_lessons": total_lessons,
        "total_projects": total_projects,
        "total_interviews": total_interviews,
        "cache_entries": cache_entries,
    }
