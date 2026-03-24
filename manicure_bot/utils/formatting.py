# -*- coding: utf-8 -*-
"""HTML-форматирование сообщений о записях и расписании."""
from __future__ import annotations

import html
from typing import Any


def escape(s: str | None) -> str:
    return html.escape(s or "", quote=False)


def format_booking_summary(slot: dict[str, Any]) -> str:
    """Краткая информация о записи для пользователя."""
    return (
        f"📅 <b>Дата:</b> {escape(slot['date'])}\n"
        f"🕐 <b>Время:</b> {escape(slot['time'])}\n"
        f"👤 <b>Имя:</b> {escape(slot.get('client_name'))}\n"
        f"📞 <b>Телефон:</b> {escape(slot.get('client_phone'))}"
    )


def format_new_booking_for_admin(slot: dict[str, Any], tg_username: str | None) -> str:
    """Уведомление владельцу о новой записи."""
    un = f"@{escape(tg_username)}" if tg_username else "без username"
    return (
        "✨ <b>Новая запись</b>\n"
        f"👤 {escape(slot.get('client_name'))} — {escape(slot.get('client_phone'))}\n"
        f"📅 {escape(slot['date'])} 🕐 {escape(slot['time'])}\n"
        f"🆔 user_id: <code>{slot['user_id']}</code> ({un})"
    )


def format_day_schedule_channel(date_iso: str, bookings: list[dict[str, Any]]) -> str:
    """Сообщение в канал: расписание на день."""
    lines = [
        f"📆 <b>Расписание на {escape(date_iso)}</b>",
    ]
    if not bookings:
        lines.append("<i>Записей пока нет.</i>")
    else:
        for b in bookings:
            lines.append(
                f"• {escape(b['time'])} — {escape(b.get('client_name'))} "
                f"(<code>{b['user_id']}</code>)"
            )
    return "\n".join(lines)


def format_prices_message() -> str:
    """Прайс-лист (HTML)."""
    return (
        "💅 <b>Прайсы</b>\n\n"
        "Френч — <b>1000₽</b>\n"
        "Квадрат — <b>500₽</b>"
    )
