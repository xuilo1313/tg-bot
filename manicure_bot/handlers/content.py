# -*- coding: utf-8 -*-
"""
Прайсы и портфолио — без FSM, только callback-кнопки.
"""
from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from config import PORTFOLIO_URL
from keyboards.common import main_menu_keyboard
from utils.formatting import format_prices_message

router = Router(name="content")


@router.callback_query(F.data == "content:prices")
async def cb_prices(callback: CallbackQuery) -> None:
    uid = callback.from_user.id if callback.from_user else 0
    await callback.message.edit_text(
        format_prices_message(),
        reply_markup=main_menu_keyboard(uid),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "content:portfolio")
async def cb_portfolio(callback: CallbackQuery) -> None:
    uid = callback.from_user.id if callback.from_user else 0
    await callback.message.edit_text(
        "✨ <b>Портфолио</b>\n\n"
        "Нажмите кнопку ниже, чтобы открыть галерею работ.",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="Смотреть портфолио", url=PORTFOLIO_URL)],
                [InlineKeyboardButton(text="🏠 В меню", callback_data="book:menu")],
            ]
        ),
        parse_mode="HTML",
    )
    await callback.answer()
