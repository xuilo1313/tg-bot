# -*- coding: utf-8 -*-
"""
Календарь на inline-кнопках.
Показываем только даты в пределах [today, today + 30 дней], рабочие и со свободными слотами
(для клиента) или для админки — все дни в диапазоне / только рабочие в зависимости от режима.
"""
from __future__ import annotations

import calendar
import datetime as dt
from typing import Literal

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from database import repository as repo

# Префиксы callback: cal (клиент), acal (админ рабочий день), scal (админ слот), xcal (закрыть день), vcal (просмотр)


def month_bounds(
    today: dt.date,
    horizon_days: int = 30,
) -> tuple[dt.date, dt.date]:
    """Первая и последняя доступная дата для записи."""
    last = today + dt.timedelta(days=horizon_days)
    return today, last


def _dates_in_range(d0: dt.date, d1: dt.date) -> list[dt.date]:
    out: list[dt.date] = []
    cur = d0
    while cur <= d1:
        out.append(cur)
        cur += dt.timedelta(days=1)
    return out


async def calendar_keyboard(
    year: int,
    month: int,
    mode: Literal["book", "admin_work", "admin_slot", "admin_close", "admin_view"],
    user_id: int = 0,
    allowed_dates: set[str] | None = None,
) -> InlineKeyboardMarkup:
    """
    mode:
      book — только даты со свободными слотами
      admin_work — любой день в горизонте (добавить рабочий день)
      admin_slot / admin_close / admin_view — если передан allowed_dates, кликабельны только эти даты;
        иначе все дни в горизонте.
    """
    today = dt.date.today()
    d_min, d_max = month_bounds(today, 30)

    # Нормализуем отображаемый месяц в допустимый диапазон
    first = dt.date(year, month, 1)
    if first > d_max:
        year, month = d_max.year, d_max.month
    elif first < d_min.replace(day=1):
        year, month = d_min.year, d_min.month

    cal_matrix = calendar.monthcalendar(year, month)

    if mode == "book":
        selectable = await repo.list_dates_with_free_slots(d_min, d_max)
    elif mode == "admin_work":
        selectable = {d.isoformat() for d in _dates_in_range(d_min, d_max)}
    else:
        if allowed_dates is not None:
            selectable = {d for d in allowed_dates if d_min.isoformat() <= d <= d_max.isoformat()}
        else:
            selectable = {d.isoformat() for d in _dates_in_range(d_min, d_max)}

    prefix = {
        "book": "cal",
        "admin_work": "acal",
        "admin_slot": "scal",
        "admin_close": "xcal",
        "admin_view": "vcal",
    }[mode]

    rows: list[list[InlineKeyboardButton]] = []

    # Заголовок навигации
    prev_m = dt.date(year, month, 1) - dt.timedelta(days=1)
    next_m = (dt.date(year, month, 28) + dt.timedelta(days=4)).replace(day=1)
    nav_row = []
    if dt.date(prev_m.year, prev_m.month, 1) >= d_min.replace(day=1):
        nav_row.append(
            InlineKeyboardButton(
                text="«",
                callback_data=f"{prefix}:m:{prev_m.year}:{prev_m.month}",
            )
        )
    nav_row.append(
        InlineKeyboardButton(
            text=f"{calendar.month_name[month]} {year}",
            callback_data=f"{prefix}:ignore",
        )
    )
    if next_m <= d_max:
        nav_row.append(
            InlineKeyboardButton(
                text="»",
                callback_data=f"{prefix}:m:{next_m.year}:{next_m.month}",
            )
        )
    rows.append(nav_row)

    # Дни недели
    rows.append(
        [
            InlineKeyboardButton(text=d, callback_data=f"{prefix}:ignore")
            for d in ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
        ]
    )

    for week in cal_matrix:
        row_buttons: list[InlineKeyboardButton] = []
        for weekday_index, day in enumerate(week):
            if day == 0:
                row_buttons.append(InlineKeyboardButton(text=" ", callback_data=f"{prefix}:ignore"))
                continue
            current = dt.date(year, month, day)
            if current < d_min or current > d_max:
                row_buttons.append(InlineKeyboardButton(text="·", callback_data=f"{prefix}:ignore"))
                continue

            ds = current.isoformat()
            if ds not in selectable:
                row_buttons.append(InlineKeyboardButton(text="·", callback_data=f"{prefix}:ignore"))
            else:
                row_buttons.append(
                    InlineKeyboardButton(
                        text=str(day),
                        callback_data=f"{prefix}:d:{ds}",
                    )
                )
        rows.append(row_buttons)

    back_cb = "admin:menu" if mode != "book" else "book:menu"
    rows.append([InlineKeyboardButton(text="◀️ Назад", callback_data=back_cb)])

    return InlineKeyboardMarkup(inline_keyboard=rows)
