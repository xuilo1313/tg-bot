# -*- coding: utf-8 -*-
"""Reply и inline-клавиатуры: меню, подписка, подтверждения."""
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from config import ADMIN_ID, CHANNEL_LINK, PORTFOLIO_URL


def main_menu_keyboard(user_id: int) -> InlineKeyboardMarkup:
    """Главное меню клиента (+ админ при совпадении ID)."""
    rows = [
        [
            InlineKeyboardButton(text="📅 Записаться", callback_data="book:start"),
            InlineKeyboardButton(text="📋 Моя запись", callback_data="book:my"),
        ],
        [
            InlineKeyboardButton(text="💅 Прайсы", callback_data="content:prices"),
            InlineKeyboardButton(text="✨ Портфолио", callback_data="content:portfolio"),
        ],
    ]
    if user_id == ADMIN_ID:
        rows.append([InlineKeyboardButton(text="⚙️ Админ-панель", callback_data="admin:menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def subscription_keyboard() -> InlineKeyboardMarkup:
    """Подписка на канал + проверка."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Подписаться", url=CHANNEL_LINK)],
            [InlineKeyboardButton(text="Проверить подписку", callback_data="sub:check")],
        ]
    )


def admin_menu_keyboard() -> InlineKeyboardMarkup:
    """Корень админ-панели."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="➕ Рабочий день", callback_data="admin:aw")],
            [InlineKeyboardButton(text="➕ Слот времени", callback_data="admin:as")],
            [InlineKeyboardButton(text="➖ Удалить слот", callback_data="admin:rs")],
            [InlineKeyboardButton(text="❌ Отменить запись клиента", callback_data="admin:cb")],
            [InlineKeyboardButton(text="🚫 Закрыть день", callback_data="admin:cd")],
            [InlineKeyboardButton(text="👁 Расписание на дату", callback_data="admin:vs")],
            [InlineKeyboardButton(text="◀️ В меню", callback_data="admin:back")],
        ]
    )


def confirm_cancel_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Да, отменить", callback_data="book:cancel_yes"),
                InlineKeyboardButton(text="⬅️ Нет", callback_data="book:cancel_no"),
            ],
        ]
    )


def booking_confirm_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Подтвердить", callback_data="book:confirm_yes"),
                InlineKeyboardButton(text="❌ Отмена", callback_data="book:confirm_no"),
            ],
        ]
    )


def portfolio_keyboard() -> InlineKeyboardMarkup:
    """Inline-кнопка со ссылкой на портфолио."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Смотреть портфолио", url=PORTFOLIO_URL)],
        ]
    )


def time_slots_keyboard(
    date_iso: str,
    slot_ids: list[int],
    times: list[str],
    prefix: str = "t",
) -> InlineKeyboardMarkup:
    """Сетка времён для записи (prefix t) или админки (prefix at)."""
    buttons: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for sid, tm in zip(slot_ids, times):
        row.append(InlineKeyboardButton(text=tm, callback_data=f"{prefix}:{sid}"))
        if len(row) == 3:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(text="◀️ К датам", callback_data="book:back_date")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def admin_slot_remove_keyboard(slots: list[dict]) -> InlineKeyboardMarkup:
    """Слоты для удаления: rsid:id"""
    rows: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for s in slots:
        label = f"{s['time']}" + (" 🔒" if s["user_id"] else "")
        row.append(
            InlineKeyboardButton(
                text=label,
                callback_data=f"rsid:{s['id']}",
            )
        )
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([InlineKeyboardButton(text="◀️ Админка", callback_data="admin:menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_slot_times_keyboard(date_iso: str) -> InlineKeyboardMarkup:
    """
    Сетка стандартных времён для добавления слота (09:00–20:00, шаг 30 мин).
    callback: ast|YYYY-MM-DD|HHMM
    """
    rows: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for h in range(9, 21):
        for minute in (0, 30):
            if h == 20 and minute == 30:
                continue
            t = f"{h:02d}:{minute:02d}"
            hhmm = f"{h:02d}{minute:02d}"
            row.append(
                InlineKeyboardButton(
                    text=t,
                    callback_data=f"ast|{date_iso}|{hhmm}",
                )
            )
            if len(row) == 4:
                rows.append(row)
                row = []
    if row:
        rows.append(row)
    rows.append([InlineKeyboardButton(text="◀️ Админка", callback_data="admin:menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_cancel_booking_keyboard(bookings: list[dict]) -> InlineKeyboardMarkup:
    """Отмена записи: cbid:slot_id"""
    rows: list[list[InlineKeyboardButton]] = []
    for b in bookings:
        text = f"{b['date']} {b['time']} — {b['client_name'] or '?'}"
        if len(text) > 58:
            text = text[:55] + "..."
        rows.append(
            [
                InlineKeyboardButton(
                    text=text,
                    callback_data=f"cbid:{b['id']}",
                )
            ]
        )
    rows.append([InlineKeyboardButton(text="◀️ Админка", callback_data="admin:menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
