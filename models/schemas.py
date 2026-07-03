"""Pydantic-модели для структурированных ответов AI и доменных сущностей."""

from pydantic import BaseModel, Field


class LessonContent(BaseModel):
    theory: str = ""
    task: str = ""


class SolutionResult(BaseModel):
    correct: bool = False
    feedback: str = ""
    score: int = Field(default=0, ge=0, le=10)


class WeekPlan(BaseModel):
    week: int
    topics: list[str] = Field(default_factory=list)
    subtopics: list[str] = Field(default_factory=list)


class Roadmap(BaseModel):
    weeks: list[WeekPlan] = Field(default_factory=list)

    def first_topic(self) -> str:
        if self.weeks and self.weeks[0].topics:
            return self.weeks[0].topics[0]
        return "Введение"
