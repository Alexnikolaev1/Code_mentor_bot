"""Обработчик нераспознанных сообщений (подключается последним)."""

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from keyboards.menus import main_menu_keyboard

router = Router(name="fallback")


@router.message(F.text, StateFilter(None))
async def unknown_text(message: Message, state: FSMContext) -> None:
    await message.answer(
        "Не понял команду. Выберите действие в меню или напишите /help.",
        reply_markup=main_menu_keyboard(),
    )
