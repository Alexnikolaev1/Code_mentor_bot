# utils/rate_limiter.py
"""
Простой in-memory rate limiter (скользящее окно 60 секунд).
Защищает бесплатную квоту Gemini API от превышения:
  - не более GEMINI_RATE_PER_USER_PER_MIN запросов от одного пользователя в минуту
  - не более GEMINI_RATE_GLOBAL_PER_MIN запросов суммарно по всем пользователям в минуту

Хранит временные метки запросов в памяти процесса. Для одного инстанса на Railway
этого достаточно (не нужен Redis).
"""

import time
from collections import defaultdict, deque

from config import GEMINI_RATE_GLOBAL_PER_MIN, GEMINI_RATE_PER_USER_PER_MIN

WINDOW_SECONDS = 60


class RateLimiter:
    def __init__(self, per_user_limit: int, global_limit: int, window: int = WINDOW_SECONDS):
        self.per_user_limit = per_user_limit
        self.global_limit = global_limit
        self.window = window
        self._user_timestamps: dict[int, deque] = defaultdict(deque)
        self._global_timestamps: deque = deque()

    def _trim(self, dq: deque, now: float) -> None:
        while dq and now - dq[0] > self.window:
            dq.popleft()

    def allow(self, user_id: int) -> bool:
        """Проверяет, можно ли выполнить запрос прямо сейчас. Не резервирует слот."""
        now = time.monotonic()
        user_dq = self._user_timestamps[user_id]
        self._trim(user_dq, now)
        self._trim(self._global_timestamps, now)

        if len(user_dq) >= self.per_user_limit:
            return False
        if len(self._global_timestamps) >= self.global_limit:
            return False
        return True

    def register(self, user_id: int) -> None:
        """Фиксирует факт выполненного запроса."""
        now = time.monotonic()
        self._user_timestamps[user_id].append(now)
        self._global_timestamps.append(now)

    def seconds_until_free(self, user_id: int) -> int:
        """Сколько секунд подождать, прежде чем лимит освободится."""
        now = time.monotonic()
        user_dq = self._user_timestamps[user_id]
        self._trim(user_dq, now)
        self._trim(self._global_timestamps, now)

        candidates = []
        if len(user_dq) >= self.per_user_limit and user_dq:
            candidates.append(self.window - (now - user_dq[0]))
        if len(self._global_timestamps) >= self.global_limit and self._global_timestamps:
            candidates.append(self.window - (now - self._global_timestamps[0]))
        return max(1, int(max(candidates))) if candidates else 0


# Единый инстанс на весь процесс — импортируется во всех сервисах
gemini_rate_limiter = RateLimiter(
    per_user_limit=GEMINI_RATE_PER_USER_PER_MIN,
    global_limit=GEMINI_RATE_GLOBAL_PER_MIN,
)
