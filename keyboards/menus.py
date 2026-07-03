"""Клавиатуры бота: главное меню, онбординг, настройки."""

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from config import DEFAULT_REMINDER_TIME


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📖 Урок"), KeyboardButton(text="📊 Прогресс")],
            [KeyboardButton(text="💻 Задать код"), KeyboardButton(text="📁 Проект")],
            [KeyboardButton(text="🎤 Собеседование"), KeyboardButton(text="📄 Резюме")],
            [KeyboardButton(text="⚙️ Настройки"), KeyboardButton(text="❓ Помощь")],
        ],
        resize_keyboard=True,
    )


def language_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Python"), KeyboardButton(text="JavaScript")],
            [KeyboardButton(text="SQL"), KeyboardButton(text="Другое")],
        ],
        resize_keyboard=True,
    )


def level_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Полный ноль")],
            [KeyboardButton(text="Немного знаю")],
            [KeyboardButton(text="Уверенный новичок")],
        ],
        resize_keyboard=True,
    )


def goal_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Трудоустройство")],
            [KeyboardButton(text="Pet-проект")],
            [KeyboardButton(text="Автоматизация задач")],
        ],
        resize_keyboard=True,
    )


def minutes_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="10"), KeyboardButton(text="15")],
            [KeyboardButton(text="20"), KeyboardButton(text="30")],
        ],
        resize_keyboard=True,
    )


def settings_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="⏰ Изменить время урока", callback_data="settings:time")],
            [InlineKeyboardButton(text="⏱ Изменить минуты в день", callback_data="settings:minutes")],
            [InlineKeyboardButton(text="🌍 Изменить часовой пояс", callback_data="settings:timezone")],
        ]
    )


def timezone_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Москва (UTC+3)", callback_data="settings:tz:Europe/Moscow"),
                InlineKeyboardButton(text="Киев (UTC+2)", callback_data="settings:tz:Europe/Kyiv"),
            ],
            [
                InlineKeyboardButton(text="Алматы (UTC+5)", callback_data="settings:tz:Asia/Almaty"),
                InlineKeyboardButton(text="UTC", callback_data="settings:tz:UTC"),
            ],
        ]
    )


LEVEL_MAP = {
    "полный ноль": "beginner",
    "немного знаю": "advanced_beginner",
    "уверенный новичок": "intermediate",
}

GOAL_MAP = {
    "трудоустройство": "employment",
    "pet-проект": "pet_project",
    "автоматизация задач": "automation",
}

LEVEL_LABELS = {
    "beginner": "Полный ноль",
    "advanced_beginner": "Немного знаю",
    "intermediate": "Уверенный новичок",
}

GOAL_LABELS = {
    "employment": "Трудоустройство",
    "pet_project": "Pet-проект",
    "automation": "Автоматизация задач",
}

HELP_TEXT = (
    "🤖 <b>CODE MENTOR AI</b> — команды:\n\n"
    "/start — регистрация / главное меню\n"
    "/lesson — получить сегодняшний урок\n"
    "/voice — озвучить теорию последнего урока\n"
    "/review — проверить свой код\n"
    "/project — проект для портфолио\n"
    "/interview — mock-собеседование\n"
    "/resume — сгенерировать резюме\n"
    "/settings — настройки профиля\n"
    "/stats — статистика и прогресс\n"
    "/cancel — отменить текущее действие"
)

ONBOARDING_HINT = (
    f"Сначала пройдите регистрацию через /start.\n"
    f"Это займёт пару минут — и вы получите персональную дорожную карту."
)
