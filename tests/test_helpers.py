"""Тесты утилит helpers."""

import json

from utils.helpers import extract_json, exp_to_level, next_roadmap_topic, split_message, truncate


def test_extract_json_plain():
    data = extract_json('{"a": 1}')
    assert data == {"a": 1}


def test_extract_json_markdown_fence():
    raw = '```json\n{"theory": "x", "task": "y"}\n```'
    data = extract_json(raw)
    assert data["theory"] == "x"


def test_extract_json_embedded():
    raw = 'Вот ответ: {"correct": true, "score": 8} — готово'
    data = extract_json(raw)
    assert data["correct"] is True


def test_extract_json_invalid():
    assert extract_json("not json at all") is None


def test_exp_to_level():
    assert "Новичок" in exp_to_level(10)
    assert "Мастер" in exp_to_level(1000)


def test_truncate():
    assert len(truncate("a" * 5000)) < 5000


def test_split_message():
    text = "a" * 5000
    chunks = split_message(text, chunk_size=1000)
    assert len(chunks) > 1
    assert "".join(chunks) == text


def test_next_roadmap_topic():
    roadmap = {"weeks": [{"week": 1, "topics": ["A", "B"]}, {"week": 2, "topics": ["C"]}]}
    assert next_roadmap_topic(roadmap, "A") == "B"
    assert next_roadmap_topic(roadmap, "C") == "C"
