"""Персистентное FSM-хранилище в SQLite — состояние сохраняется при перезапуске бота."""

import json
import logging
from typing import Any

from aiogram.fsm.state import State
from aiogram.fsm.storage.base import BaseStorage, StateType, StorageKey

import database as db

logger = logging.getLogger(__name__)


class SQLiteStorage(BaseStorage):
    async def set_state(self, key: StorageKey, state: StateType = None) -> None:
        state_str = state.state if isinstance(state, State) else state
        async with db.get_db() as conn:
            await conn.execute(
                """INSERT INTO fsm_storage (bot_id, chat_id, user_id, destiny, state, data)
                   VALUES (?, ?, ?, ?, ?, '{}')
                   ON CONFLICT(bot_id, chat_id, user_id, destiny)
                   DO UPDATE SET state = excluded.state""",
                (key.bot_id, key.chat_id, key.user_id, key.destiny or "default", state_str),
            )
            await conn.commit()

    async def get_state(self, key: StorageKey) -> str | None:
        async with db.get_db() as conn:
            cursor = await conn.execute(
                """SELECT state FROM fsm_storage
                   WHERE bot_id = ? AND chat_id = ? AND user_id = ? AND destiny = ?""",
                (key.bot_id, key.chat_id, key.user_id, key.destiny or "default"),
            )
            row = await cursor.fetchone()
            return row[0] if row else None

    async def set_data(self, key: StorageKey, data: dict[str, Any]) -> None:
        data_json = json.dumps(data, ensure_ascii=False)
        async with db.get_db() as conn:
            await conn.execute(
                """INSERT INTO fsm_storage (bot_id, chat_id, user_id, destiny, state, data)
                   VALUES (?, ?, ?, ?, NULL, ?)
                   ON CONFLICT(bot_id, chat_id, user_id, destiny)
                   DO UPDATE SET data = excluded.data""",
                (key.bot_id, key.chat_id, key.user_id, key.destiny or "default", data_json),
            )
            await conn.commit()

    async def get_data(self, key: StorageKey) -> dict[str, Any]:
        async with db.get_db() as conn:
            cursor = await conn.execute(
                """SELECT data FROM fsm_storage
                   WHERE bot_id = ? AND chat_id = ? AND user_id = ? AND destiny = ?""",
                (key.bot_id, key.chat_id, key.user_id, key.destiny or "default"),
            )
            row = await cursor.fetchone()
            if not row or not row[0]:
                return {}
            try:
                return json.loads(row[0])
            except json.JSONDecodeError:
                logger.warning("Повреждённые FSM-данные для user_id=%s", key.user_id)
                return {}

    async def close(self) -> None:
        pass
