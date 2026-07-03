"""Централизованные FSM-состояния бота."""

from aiogram.fsm.state import State, StatesGroup


class Onboarding(StatesGroup):
    waiting_name = State()
    waiting_language = State()
    waiting_level = State()
    waiting_goal = State()
    waiting_minutes = State()
    waiting_time = State()


class LessonState(StatesGroup):
    waiting_solution = State()


class ReviewState(StatesGroup):
    waiting_code = State()


class ProjectState(StatesGroup):
    waiting_snippet = State()


class InterviewState(StatesGroup):
    answering = State()


class SettingsState(StatesGroup):
    waiting_new_time = State()
    waiting_new_minutes = State()
