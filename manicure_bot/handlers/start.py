# -*- coding: utf-8 -*-
"""Команда /start и возврат в главное меню."""
from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from keyboards.common import main_menu_keyboard

router = Router(name="start")


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    uid = message.from_user.id if message.from_user else 0
    await message.answer(
        "👋 <b>Добро пожаловать!</b>\n\n"
        "Здесь можно записаться к мастеру маникюра, посмотреть прайс и портфолио.\n"
        "Выберите действие:",
        reply_markup=main_menu_keyboard(uid),
        parse_mode="HTML",
    )


@router.callback_query(F.data.regexp(r"^(cal|acal|scal|xcal|vcal):ignore$"))
async def cb_inline_ignore(callback: CallbackQuery) -> None:
    """Пустые ячейки календаря и заголовки — без действия (не глушим другие колбэки)."""
    await callback.answer()


@router.callback_query(F.data == "book:menu")
async def cb_main_menu(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    uid = callback.from_user.id if callback.from_user else 0
    await callback.message.edit_text(
        "🏠 <b>Главное меню</b>\nВыберите действие:",
        reply_markup=main_menu_keyboard(uid),
        parse_mode="HTML",
    )
    await callback.answer()
