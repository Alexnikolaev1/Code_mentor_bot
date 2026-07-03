"""Тесты Pydantic-схем."""

import pytest
from pydantic import ValidationError

from models.schemas import LessonContent, Roadmap, SolutionResult


def test_lesson_content():
    lesson = LessonContent(theory="t", task="task")
    assert lesson.task == "task"


def test_solution_result_score_bounds():
    result = SolutionResult(correct=True, feedback="ok", score=10)
    assert result.score == 10
    with pytest.raises(ValidationError):
        SolutionResult(correct=True, feedback="ok", score=11)


def test_roadmap_first_topic():
    roadmap = Roadmap(weeks=[{"week": 1, "topics": ["Variables"], "subtopics": []}])
    assert roadmap.first_topic() == "Variables"


def test_roadmap_empty():
    roadmap = Roadmap()
    assert roadmap.first_topic() == "Введение"
