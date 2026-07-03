# CODE MENTOR AI 🤖

Персональный AI-наставник по программированию в Telegram: индивидуальная дорожная карта,
ежедневные уроки по 10 минут, проверка кода, проекты для портфолио, mock-собеседования,
резюме и геймификация (exp, стрик).

## Стек
- Python 3.11+
- aiogram 3.x (async)
- SQLite (через aiosqlite, WAL-режим)
- aiohttp (webhook на Railway, shared HTTP-сессия для API)
- Google Gemini 1.5 Flash — генерация контента
- Groq Whisper Large v3 — распознавание голоса
- edge-tts — озвучка текста (бесплатно, без ключа)
- python-dotenv — загрузка `.env` при старте

## Быстрый старт (локально)

```bash
python -m venv venv
venv\Scripts\activate          # Windows
pip install -r requirements.txt
copy .env.example .env         # заполните TELEGRAM_BOT_TOKEN, GEMINI_API_KEY, GROQ_API_KEY
python bot.py
```

Если `WEBHOOK_HOST` не задан — бот автоматически запустится в режиме **long polling**.

## Деплой на Railway

1. Создайте проект на [Railway](https://railway.app) из этого репозитория.
2. Добавьте переменные окружения: `TELEGRAM_BOT_TOKEN`, `GEMINI_API_KEY`, `GROQ_API_KEY`, `WEBHOOK_HOST`.
3. `Procfile`: `web: python bot.py`.

## Команды бота

| Команда        | Описание                                              |
|----------------|--------------------------------------------------------|
| `/start`       | Регистрация / главное меню                              |
| `/lesson`      | Получить сегодняшний урок                                |
| `/voice`       | Озвучить теорию последнего урока (Edge TTS)              |
| `/review`      | Проверить свой код (свободный code review)               |
| `/project`     | Получить/продолжить проект для портфолио                 |
| `/project_new` | Начать новый проект (текущий помечается завершённым)      |
| `/interview`   | Mock-собеседование (текст или голос)                      |
| `/resume`      | Сгенерировать резюме и сопроводительное письмо             |
| `/settings`    | Настройки профиля (время, минуты, часовой пояс)            |
| `/stats`       | Прогресс, exp, стрик, дорожная карта                       |
| `/cancel`      | Отменить текущее действие (FSM)                            |
| `/help`        | Список команд                                            |

## Архитектура

```
code_mentor_bot/
├── bot.py                    # точка входа (polling / webhook)
├── app/
│   └── factory.py            # сборка Bot + Dispatcher, middleware, команды
├── config.py                 # конфигурация из .env
├── database.py               # SQLite (единое соединение, миграции)
├── handlers/                 # роутеры по функциям
│   ├── start.py              # онбординг, /help, /cancel
│   ├── daily.py              # уроки, проверка решений, /voice
│   ├── code_review.py        # свободный code review
│   ├── projects.py           # проекты для портфолио
│   ├── interview.py          # mock-собеседование
│   ├── resume.py             # резюме
│   ├── settings.py           # настройки и /stats
│   └── fallback.py           # нераспознанные сообщения
├── services/
│   ├── gemini_service.py     # Gemini API
│   ├── groq_service.py       # Groq Whisper
│   ├── tts.py                # edge-tts
│   ├── scheduler.py          # ежедневные уроки и напоминания
│   └── http_session.py       # переиспользуемая aiohttp-сессия
├── middlewares/
│   ├── error_handler.py      # глобальный перехват ошибок
│   └── logging_middleware.py # отладочное логирование
├── filters/
│   └── onboarded.py          # фильтр IsOnboarded
├── states/
│   └── states.py             # централизованные FSM-состояния
├── keyboards/
│   └── menus.py              # клавиатуры и константы UI
├── utils/
│   ├── helpers.py            # JSON-парсинг, форматирование
│   ├── timezone.py           # часовые пояса
│   ├── roadmaps.py           # fallback-дорожные карты
│   ├── rate_limiter.py       # защита квот Gemini
│   └── cache.py              # кэш уроков в SQLite
├── storage/
│   └── sqlite_storage.py   # персистентное FSM-хранилище
├── models/
│   └── schemas.py          # Pydantic-модели
├── tests/                  # unit-тесты (pytest)
├── Dockerfile
├── .github/workflows/ci.yml
└── data/
    └── roadmaps.json         # статические карты (Python, JS, SQL)
```

## Админ-команды

Задайте свой Telegram `user_id` в `ADMIN_IDS` (через запятую):

| Команда | Описание |
|---------|----------|
| `/admin` | Список админ-команд |
| `/admin_stats` | Статистика бота |
| `/admin_broadcast <текст>` | Рассылка всем пользователям |

## Ключевые улучшения

- **Middleware**: глобальный перехват ошибок и логирование апдейтов.
- **Фильтр `IsOnboarded`**: единая проверка регистрации вместо дублирования.
- **SQLite FSM storage**: состояние диалога сохраняется при перезапуске бота.
- **Часовые пояса**: уроки приходят в `reminder_time` по локальному времени пользователя.
- **Авто-уроки по расписанию**: планировщик устанавливает FSM — ответ на задание принимается без повторного `/lesson`.
- **Голосовые ответы**: на ежедневные уроки можно отвечать голосом (Groq Whisper).
- **Pydantic-модели**: валидация ответов AI (урок, проверка решения, roadmap).
- **Админ-панель**: `/admin_stats`, `/admin_broadcast` (задайте `ADMIN_IDS` в `.env`).
- **Очистка кэша**: просроченные записи удаляются ежедневно в 03:00 UTC.
- **Тесты**: `pytest tests/` — 18 unit-тестов.
- **Docker**: `docker build -t code-mentor-bot . && docker run --env-file .env code-mentor-bot`
- **CI**: GitHub Actions запускает тесты при push/PR.

## Защита бесплатных квот

- Rate limiter: 5 запросов/мин на пользователя, 14 суммарно.
- Кэш уроков: одинаковые тема+уровень+язык не генерируются повторно 24 часа.
