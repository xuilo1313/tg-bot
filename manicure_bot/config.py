# -*- coding: utf-8 -*-
"""
Параметры бота. Задайте переменные окружения или отредактируйте значения по умолчанию.
Рекомендуется использовать файл .env (см. README).
"""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

# Токен от @BotFather
BOT_TOKEN: str = os.getenv("BOT_TOKEN", "ВАШ_ТОКЕН")

# ID администратора (Telegram user id, число)
ADMIN_ID: int = int(os.getenv("ADMIN_ID", "0"))

# Канал для проверки подписки: @username или -100...
CHANNEL_ID: str | int = os.getenv("CHANNEL_ID", "@your_channel")
if isinstance(CHANNEL_ID, str) and CHANNEL_ID.lstrip("-").isdigit():
    CHANNEL_ID = int(CHANNEL_ID)

# Ссылка «Подписаться» (https://t.me/...)
CHANNEL_LINK: str = os.getenv("CHANNEL_LINK", "https://t.me/your_channel")

# Канал, куда отправляется расписание на день (может совпадать с CHANNEL_ID)
SCHEDULE_CHANNEL_ID: str | int = os.getenv("SCHEDULE_CHANNEL_ID", str(CHANNEL_ID))
if isinstance(SCHEDULE_CHANNEL_ID, str) and SCHEDULE_CHANNEL_ID.lstrip("-").isdigit():
    SCHEDULE_CHANNEL_ID = int(SCHEDULE_CHANNEL_ID)

# Путь к SQLite
DATABASE_PATH: str = os.getenv("DATABASE_PATH", str(Path(__file__).resolve().parent / "salon.db"))

# Часовой пояс для слотов и напоминаний (например, Europe/Moscow)
TIMEZONE: str = os.getenv("TIMEZONE", "Europe/Moscow")

# Ссылка на портфолио (Pinterest и т.д.)
PORTFOLIO_URL: str = os.getenv(
    "PORTFOLIO_URL",
    "https://ru.pinterest.com/crystalwithluv/_created/",
)
