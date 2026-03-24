# -*- coding: utf-8 -*-
"""Подключение к SQLite и создание таблиц."""
import aiosqlite

from config import DATABASE_PATH

# Имя файла БД передаётся из конфига
DB_PATH = DATABASE_PATH

SCHEMA = """
-- Рабочие дни (в эти даты мастер принимает, можно добавлять слоты)
CREATE TABLE IF NOT EXISTS work_days (
    date TEXT PRIMARY KEY
);

-- Полностью закрытые дни (не показываются клиентам)
CREATE TABLE IF NOT EXISTS closed_days (
    date TEXT PRIMARY KEY
);

-- Слоты: одна строка = одно время в конкретный день
CREATE TABLE IF NOT EXISTS slots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    time TEXT NOT NULL,
    user_id INTEGER,
    client_name TEXT,
    client_phone TEXT,
    reminder_job_id TEXT,
    UNIQUE (date, time)
);

CREATE INDEX IF NOT EXISTS idx_slots_date ON slots(date);
CREATE INDEX IF NOT EXISTS idx_slots_user ON slots(user_id);
"""


async def get_connection() -> aiosqlite.Connection:
    """Новое соединение (для коротких операций)."""
    conn = await aiosqlite.connect(DB_PATH)
    conn.row_factory = aiosqlite.Row
    return conn


async def init_db() -> None:
    """Создаёт таблицы при первом запуске."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript(SCHEMA)
        await db.commit()
