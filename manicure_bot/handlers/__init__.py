# -*- coding: utf-8 -*-
"""Регистрация роутеров."""
from aiogram import Router

from handlers import admin, booking, content, start


def setup_routers() -> Router:
    root = Router()
    root.include_router(start.router)
    root.include_router(content.router)
    root.include_router(booking.router)
    root.include_router(admin.router)
    return root
