# -*- coding: utf-8 -*-
"""Общие объекты на время работы процесса (планировщик)."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from apscheduler.schedulers.asyncio import AsyncIOScheduler

scheduler: AsyncIOScheduler | None = None


def set_scheduler(s: AsyncIOScheduler | None) -> None:
    global scheduler
    scheduler = s
