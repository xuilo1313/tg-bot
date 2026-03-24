# -*- coding: utf-8 -*-
"""
Планировщик APScheduler: напоминание за 24 часа до визита.
После перезапуска бота задачи восстанавливаются из БД.
"""
from __future__ import annotations

import datetime as dt
import logging
from zoneinfo import ZoneInfo

from aiogram import Bot
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from database import repository as repo

logger = logging.getLogger(__name__)

REMINDER_JOB_PREFIX = "reminder_slot_"


def _slot_job_id(slot_id: int) -> str:
    return f"{REMINDER_JOB_PREFIX}{slot_id}"


async def _send_reminder(bot: Bot, user_id: int, time_str: str) -> None:
    """Текст напоминания по ТЗ."""
    text = (
        f"Напоминаем, что вы записаны на наращивание ресниц завтра в {time_str}.\n"
        f"Ждём вас!"
    )
    try:
        await bot.send_message(user_id, text)
    except Exception as e:
        logger.warning("Не удалось отправить напоминание user_id=%s: %s", user_id, e)


def remove_reminder_job(scheduler: AsyncIOScheduler | None, slot_id: int) -> None:
    """Удаляет задачу напоминания (при отмене записи)."""
    if scheduler is None:
        return
    jid = _slot_job_id(slot_id)
    try:
        scheduler.remove_job(jid)
    except Exception:
        pass


def schedule_booking_reminder(
    scheduler: AsyncIOScheduler,
    bot: Bot,
    slot_id: int,
    user_id: int,
    date_iso: str,
    time_str: str,
    tz_name: str,
) -> str | None:
    """
    Планирует напоминание на (дата+время визита − 24 часа).
    Если до визита меньше 24 часов — возвращает None (задача не создаётся).
    """
    tz = ZoneInfo(tz_name)
    apt_naive = dt.datetime.strptime(f"{date_iso} {time_str}", "%Y-%m-%d %H:%M")
    apt = apt_naive.replace(tzinfo=tz)
    remind_at = apt - dt.timedelta(hours=24)
    now = dt.datetime.now(tz)
    if remind_at <= now:
        return None

    jid = _slot_job_id(slot_id)
    scheduler.add_job(
        _send_reminder,
        trigger="date",
        run_date=remind_at,
        kwargs={"bot": bot, "user_id": user_id, "time_str": time_str},
        id=jid,
        replace_existing=True,
        misfire_grace_time=3600,
    )
    return jid


def remove_all_reminder_jobs(scheduler: AsyncIOScheduler) -> None:
    """Удаляет все задачи напоминаний (перед восстановлением из БД)."""
    for job in scheduler.get_jobs():
        if job.id and job.id.startswith(REMINDER_JOB_PREFIX):
            try:
                scheduler.remove_job(job.id)
            except Exception:
                pass


async def restore_reminders_from_db(
    scheduler: AsyncIOScheduler,
    bot: Bot,
    tz_name: str,
) -> None:
    """
    При старте бота: пересоздаём напоминания по всем активным записям.
    """
    remove_all_reminder_jobs(scheduler)
    slots = await repo.get_all_booked_slots()
    tz = ZoneInfo(tz_name)
    now = dt.datetime.now(tz)

    for s in slots:
        sid = s["id"]
        uid = s["user_id"]
        if uid is None:
            continue
        date_iso = s["date"]
        time_str = s["time"]
        apt_naive = dt.datetime.strptime(f"{date_iso} {time_str}", "%Y-%m-%d %H:%M")
        apt = apt_naive.replace(tzinfo=tz)
        remind_at = apt - dt.timedelta(hours=24)
        if remind_at <= now:
            await repo.set_reminder_job_id(sid, None)
            continue
        jid = schedule_booking_reminder(
            scheduler,
            bot,
            sid,
            uid,
            date_iso,
            time_str,
            tz_name,
        )
        await repo.set_reminder_job_id(sid, jid)
