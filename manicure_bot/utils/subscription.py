# -*- coding: utf-8 -*-
"""Проверка подписки на канал через getChatMember."""
from aiogram import Bot
from aiogram.enums import ChatMemberStatus

from config import CHANNEL_ID


async def is_user_subscribed(bot: Bot, user_id: int) -> bool:
    """
    True, если пользователь состоит в канале (или является админом/владельцем).
    Бот должен быть администратором канала, иначе метод может вернуть ошибку.
    """
    try:
        member = await bot.get_chat_member(chat_id=CHANNEL_ID, user_id=user_id)
    except Exception:
        return False
    return member.status in (
        ChatMemberStatus.CREATOR,
        ChatMemberStatus.ADMINISTRATOR,
        ChatMemberStatus.MEMBER,
        ChatMemberStatus.RESTRICTED,
    )
