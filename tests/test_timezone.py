"""Тесты часовых поясов."""

from utils.timezone import is_valid_time, local_time_str, today_local


def test_is_valid_time():
    assert is_valid_time("19:00")
    assert is_valid_time("00:00")
    assert is_valid_time("23:59")
    assert not is_valid_time("25:00")
    assert not is_valid_time("abc")
    assert not is_valid_time("19")


def test_local_time_str_format():
    result = local_time_str("UTC")
    assert len(result) == 5
    assert ":" in result


def test_today_local():
    today = today_local("Europe/Moscow")
    assert today.year >= 2024
