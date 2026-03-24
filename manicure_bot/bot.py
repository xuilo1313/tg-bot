# -*- coding: utf-8 -*-
"""
Точка входа: запуск polling, БД, планировщик напоминаний.
Запуск из папки проекта:  python bot.py
"""
from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from apscheduler.schedulers.asyncio import AsyncIOScheduler

# Корень проекта в sys.path для импортов при запуске python bot.py
_ROOT = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from config import ADMIN_ID, BOT_TOKEN, TIMEZONE  # noqa: E402
from database.db import init_db  # noqa: E402
from handlers import setup_routers  # noqa: E402
from utils.app_state import set_scheduler  # noqa: E402
from utils.scheduler_manager import restore_reminders_from_db  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def main() -> None:
    if not BOT_TOKEN or BOT_TOKEN == "ВАШ_ТОКЕН":
        logger.error("Укажите BOT_TOKEN в .env или config.py")
        sys.exit(1)
    if not ADMIN_ID:
        logger.error("Укажите ADMIN_ID в .env или config.py")
        sys.exit(1)

    await init_db()

    bot = Bot(
        BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(setup_routers())

    tz = ZoneInfo(TIMEZONE)
    scheduler = AsyncIOScheduler(timezone=tz)
    set_scheduler(scheduler)
    scheduler.start()
    await restore_reminders_from_db(scheduler, bot, TIMEZONE)
    logger.info("Планировщик напоминаний восстановлен из БД")

    logger.info("Бот запущен (polling)")
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Остановка")
