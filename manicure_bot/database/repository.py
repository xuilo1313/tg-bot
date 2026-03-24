# -*- coding: utf-8 -*-
"""Запросы к SQLite: слоты, записи, рабочие и закрытые дни."""
from __future__ import annotations

import datetime as dt
from typing import Any

import aiosqlite

from database.db import DB_PATH


def _today_str() -> str:
    return dt.date.today().isoformat()


async def add_work_day(date_iso: str) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT OR IGNORE INTO work_days(date) VALUES (?)", (date_iso,))
        await db.commit()


async def remove_work_day(date_iso: str) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM work_days WHERE date = ?", (date_iso,))
        await db.commit()


async def list_work_days() -> list[str]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT date FROM work_days ORDER BY date")
        rows = await cur.fetchall()
        return [r["date"] for r in rows]


async def is_work_day(date_iso: str) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT 1 FROM work_days WHERE date = ?", (date_iso,))
        return await cur.fetchone() is not None


async def close_day(date_iso: str) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT OR IGNORE INTO closed_days(date) VALUES (?)", (date_iso,))
        await db.commit()


async def open_day(date_iso: str) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM closed_days WHERE date = ?", (date_iso,))
        await db.commit()


async def is_day_closed(date_iso: str) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT 1 FROM closed_days WHERE date = ?", (date_iso,))
        return await cur.fetchone() is not None


async def add_slot(date_iso: str, time_hhmm: str) -> int | None:
    """Добавляет свободный слот. Возвращает id или None при дубликате."""
    async with aiosqlite.connect(DB_PATH) as db:
        try:
            cur = await db.execute(
                "INSERT INTO slots(date, time) VALUES (?, ?)",
                (date_iso, time_hhmm),
            )
            await db.commit()
            return cur.lastrowid
        except aiosqlite.IntegrityError:
            return None


async def delete_slot(slot_id: int) -> tuple[bool, str]:
    """
    Удаляет слот. Если есть запись — не удаляет.
    Возвращает (успех, сообщение).
    """
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT user_id FROM slots WHERE id = ?",
            (slot_id,),
        )
        row = await cur.fetchone()
        if not row:
            return False, "Слот не найден."
        if row["user_id"] is not None:
            return False, "Сначала отмените запись на этот слот."
        await db.execute("DELETE FROM slots WHERE id = ?", (slot_id,))
        await db.commit()
        return True, "Слот удалён."


async def get_slot(slot_id: int) -> dict[str, Any] | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM slots WHERE id = ?", (slot_id,))
        row = await cur.fetchone()
        return dict(row) if row else None


async def get_active_booking_for_user(user_id: int) -> dict[str, Any] | None:
    """Одна активная запись на пользователя."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT * FROM slots WHERE user_id = ? LIMIT 1",
            (user_id,),
        )
        row = await cur.fetchone()
        return dict(row) if row else None


async def list_free_slot_ids_for_date(date_iso: str) -> list[int]:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            """
            SELECT id FROM slots
            WHERE date = ? AND user_id IS NULL
            ORDER BY time
            """,
            (date_iso,),
        )
        rows = await cur.fetchall()
        return [r[0] for r in rows]


async def list_free_slots_for_date(date_iso: str) -> list[tuple[int, str]]:
    """Свободные слоты: (id, time)."""
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            """
            SELECT id, time FROM slots
            WHERE date = ? AND user_id IS NULL
            ORDER BY time
            """,
            (date_iso,),
        )
        rows = await cur.fetchall()
        return [(r[0], r[1]) for r in rows]


async def list_dates_with_free_slots(
    date_from: dt.date,
    date_to: dt.date,
) -> set[str]:
    """
    Даты в диапазоне [date_from, date_to]: рабочий день, не закрыт, есть свободный слот.
    """
    d1, d2 = date_from.isoformat(), date_to.isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            """
            SELECT DISTINCT s.date
            FROM slots s
            INNER JOIN work_days w ON w.date = s.date
            WHERE s.date >= ? AND s.date <= ?
              AND s.user_id IS NULL
              AND NOT EXISTS (
                  SELECT 1 FROM closed_days c WHERE c.date = s.date
              )
            ORDER BY s.date
            """,
            (d1, d2),
        )
        rows = await cur.fetchall()
        return {r[0] for r in rows}


async def book_slot_atomic(
    slot_id: int,
    user_id: int,
    name: str,
    phone: str,
) -> bool:
    """Занять слот, только если он свободен и у пользователя нет другой записи."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute(
            "SELECT id FROM slots WHERE user_id = ? LIMIT 1",
            (user_id,),
        )
        if await cur.fetchone():
            await db.execute("ROLLBACK")
            return False
        cur = await db.execute(
            """
            UPDATE slots
            SET user_id = ?, client_name = ?, client_phone = ?
            WHERE id = ? AND user_id IS NULL
            """,
            (user_id, name, phone, slot_id),
        )
        if cur.rowcount != 1:
            await db.execute("ROLLBACK")
            return False
        await db.commit()
        return True


async def cancel_user_booking(user_id: int) -> dict[str, Any] | None:
    """Снимает запись пользователя, возвращает данные слота (для напоминания/канала)."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT * FROM slots WHERE user_id = ? LIMIT 1",
            (user_id,),
        )
        row = await cur.fetchone()
        if not row:
            return None
        slot = dict(row)
        await db.execute(
            """
            UPDATE slots
            SET user_id = NULL, client_name = NULL, client_phone = NULL,
                reminder_job_id = NULL
            WHERE id = ?
            """,
            (slot["id"],),
        )
        await db.commit()
        return slot


async def cancel_booking_by_slot_id(slot_id: int) -> dict[str, Any] | None:
    """Админ: отмена по id слота."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM slots WHERE id = ?", (slot_id,))
        row = await cur.fetchone()
        if not row or row["user_id"] is None:
            return None
        slot = dict(row)
        await db.execute(
            """
            UPDATE slots
            SET user_id = NULL, client_name = NULL, client_phone = NULL,
                reminder_job_id = NULL
            WHERE id = ?
            """,
            (slot_id,),
        )
        await db.commit()
        return slot


async def set_reminder_job_id(slot_id: int, job_id: str | None) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE slots SET reminder_job_id = ? WHERE id = ?",
            (job_id, slot_id),
        )
        await db.commit()


async def get_bookings_for_date(date_iso: str) -> list[dict[str, Any]]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            """
            SELECT * FROM slots
            WHERE date = ? AND user_id IS NOT NULL
            ORDER BY time
            """,
            (date_iso,),
        )
        rows = await cur.fetchall()
        return [dict(r) for r in rows]


async def get_all_booked_slots() -> list[dict[str, Any]]:
    """Все занятые слоты (для восстановления напоминаний)."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT * FROM slots WHERE user_id IS NOT NULL",
        )
        rows = await cur.fetchall()
        return [dict(r) for r in rows]


async def list_slots_for_date_admin(date_iso: str) -> list[dict[str, Any]]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT * FROM slots WHERE date = ? ORDER BY time",
            (date_iso,),
        )
        rows = await cur.fetchall()
        return [dict(r) for r in rows]


async def list_dates_with_slots(date_from: dt.date, date_to: dt.date) -> set[str]:
    """Даты, в которых есть хотя бы один слот (для админки)."""
    d1, d2 = date_from.isoformat(), date_to.isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT DISTINCT date FROM slots WHERE date >= ? AND date <= ?",
            (d1, d2),
        )
        rows = await cur.fetchall()
        return {r[0] for r in rows}


async def list_work_days_in_range(date_from: dt.date, date_to: dt.date) -> set[str]:
    d1, d2 = date_from.isoformat(), date_to.isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT date FROM work_days WHERE date >= ? AND date <= ?",
            (d1, d2),
        )
        rows = await cur.fetchall()
        return {r[0] for r in rows}


async def list_future_bookings_summary() -> list[dict[str, Any]]:
    """Для админ-панели: предстоящие записи."""
    today = _today_str()
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            """
            SELECT * FROM slots
            WHERE user_id IS NOT NULL AND date >= ?
            ORDER BY date, time
            LIMIT 50
            """,
            (today,),
        )
        rows = await cur.fetchall()
        return [dict(r) for r in rows]
