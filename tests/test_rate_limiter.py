"""Тесты rate limiter."""

import time

from utils.rate_limiter import RateLimiter


def test_allow_within_limit():
    rl = RateLimiter(per_user_limit=3, global_limit=10, window=60)
    user = 12345
    assert rl.allow(user)
    rl.register(user)
    assert rl.allow(user)


def test_block_per_user_limit():
    rl = RateLimiter(per_user_limit=2, global_limit=100, window=60)
    user = 99
    rl.register(user)
    rl.register(user)
    assert not rl.allow(user)


def test_seconds_until_free():
    rl = RateLimiter(per_user_limit=1, global_limit=100, window=60)
    user = 1
    rl.register(user)
    assert rl.seconds_until_free(user) >= 1
