# -*- coding: utf-8 -*-
"""
Запись клиента: FSM, календарь, подписка на канал, отмена записи.
"""
from __future__ import annotations

import datetime as dt
import re

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from config import ADMIN_ID, SCHEDULE_CHANNEL_ID, TIMEZONE
from database import repository as repo
from keyboards.calendar import calendar_keyboard
from keyboards.common import (
    booking_confirm_keyboard,
    confirm_cancel_keyboard,
    main_menu_keyboard,
    subscription_keyboard,
    time_slots_keyboard,
)
from states.booking import BookingStates
from utils import app_state
from utils.formatting import (
    format_booking_summary,
    format_day_schedule_channel,
    format_new_booking_for_admin,
)
from utils.scheduler_manager import remove_reminder_job, schedule_booking_reminder
from utils.subscription import is_user_subscribed

router = Router(name="booking")


async def _ensure_subscribed(callback: CallbackQuery) -> bool:
    if not callback.from_user:
        await callback.answer("Ошибка пользователя.", show_alert=True)
        return False
    bot = callback.bot
    ok = await is_user_subscribed(bot, callback.from_user.id)
    if not ok:
        await callback.message.edit_text(
            "Для записи необходимо подписаться на канал.",
            reply_markup=subscription_keyboard(),
            parse_mode="HTML",
        )
        await callback.answer()
    return ok


@router.callback_query(F.data == "sub:check")
async def cb_check_subscription(callback: CallbackQuery, state: FSMContext) -> None:
    """Повторная проверка подписки."""
    if not callback.from_user:
        await callback.answer()
        return
    ok = await is_user_subscribed(callback.bot, callback.from_user.id)
    uid = callback.from_user.id
    if ok:
        await state.clear()
        await callback.message.edit_text(
            "✅ <b>Подписка подтверждена.</b>\n"
            "Доступ к записи открыт. Выберите действие:",
            reply_markup=main_menu_keyboard(uid),
            parse_mode="HTML",
        )
        await callback.answer("Доступ открыт")
    else:
        await callback.message.edit_text(
            "Для записи необходимо подписаться на канал.",
            reply_markup=subscription_keyboard(),
            parse_mode="HTML",
        )
        await callback.answer("Вы ещё не подписаны", show_alert=True)


@router.callback_query(F.data == "book:start")
async def cb_book_start(callback: CallbackQuery, state: FSMContext) -> None:
    """Начало записи: только при активной подписке и без другой записи."""
    if not await _ensure_subscribed(callback):
        return
    uid = callback.from_user.id
    existing = await repo.get_active_booking_for_user(uid)
    if existing:
        await callback.answer(
            "У вас уже есть активная запись. Отмените её в «Моя запись».",
            show_alert=True,
        )
        return
    await state.set_state(BookingStates.choosing_date)
    await state.update_data(slot_date=None, slot_id=None, client_name=None, client_phone=None)
    now = dt.date.today()
    kb = await calendar_keyboard(now.year, now.month, mode="book")
    await callback.message.edit_text(
        "📅 <b>Выберите дату</b>\n"
        "Показаны дни на месяц вперёд, когда есть свободные окна.",
        reply_markup=kb,
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("cal:"))
async def cb_booking_calendar(callback: CallbackQuery, state: FSMContext) -> None:
    """Листание календаря и выбор даты (клиент)."""
    current = await state.get_state()
    if current != BookingStates.choosing_date.state:
        await callback.answer()
        return
    parts = callback.data.split(":")
    prefix = parts[0]
    if prefix != "cal":
        await callback.answer()
        return
    kind = parts[1]
    if kind == "ignore":
        await callback.answer()
        return
    if kind == "m":
        y, m = int(parts[2]), int(parts[3])
        kb = await calendar_keyboard(y, m, mode="book")
        await callback.message.edit_reply_markup(reply_markup=kb)
        await callback.answer()
        return
    if kind == "d":
        date_iso = parts[2]
        pairs = await repo.list_free_slots_for_date(date_iso)
        if not pairs:
            await callback.answer("На этот день нет свободных слотов.", show_alert=True)
            return
        ids = [p[0] for p in pairs]
        times = [p[1] for p in pairs]
        await state.update_data(slot_date=date_iso)
        await state.set_state(BookingStates.choosing_time)
        kb = time_slots_keyboard(date_iso, ids, times, prefix="t")
        await callback.message.edit_text(
            f"🕐 <b>Выберите время</b> на {date_iso}:",
            reply_markup=kb,
            parse_mode="HTML",
        )
        await callback.answer()
        return
    await callback.answer()


@router.callback_query(F.data == "book:back_date")
async def cb_back_to_date(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(BookingStates.choosing_date)
    now = dt.date.today()
    kb = await calendar_keyboard(now.year, now.month, mode="book")
    await callback.message.edit_text(
        "📅 <b>Выберите дату</b>",
        reply_markup=kb,
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("t:"))
async def cb_pick_time(callback: CallbackQuery, state: FSMContext) -> None:
    if await state.get_state() != BookingStates.choosing_time.state:
        await callback.answer()
        return
    slot_id = int(callback.data.split(":")[1])
    slot = await repo.get_slot(slot_id)
    if not slot or slot["user_id"] is not None:
        await callback.answer("Слот уже занят.", show_alert=True)
        return
    await state.update_data(slot_id=slot_id, slot_date=slot["date"])
    await state.set_state(BookingStates.entering_name)
    await callback.message.edit_text(
        "👤 <b>Введите ваше имя</b> (как к вам обращаться):",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(BookingStates.entering_name, F.text)
async def msg_name(message: Message, state: FSMContext) -> None:
    name = (message.text or "").strip()
    if len(name) < 2:
        await message.answer("Имя слишком короткое. Введите ещё раз.")
        return
    await state.update_data(client_name=name)
    await state.set_state(BookingStates.entering_phone)
    await message.answer(
        "📞 <b>Введите номер телефона</b> для связи (например, +79001234567):",
        parse_mode="HTML",
    )


_PHONE_RE = re.compile(r"^[\d\s+\-()]{10,20}$")


@router.message(BookingStates.entering_phone, F.text)
async def msg_phone(message: Message, state: FSMContext) -> None:
    raw = (message.text or "").strip()
    digits = re.sub(r"\D", "", raw)
    if len(digits) < 10 or not _PHONE_RE.match(raw):
        await message.answer("Похоже на неверный номер. Введите ещё раз.")
        return
    data = await state.get_data()
    await state.update_data(client_phone=raw)
    await state.set_state(BookingStates.confirming)
    slot_id = data["slot_id"]
    slot = await repo.get_slot(slot_id)
    summary = (
        "📋 <b>Проверьте данные</b>\n\n"
        f"📅 {slot['date']} 🕐 {slot['time']}\n"
        f"👤 {data['client_name']}\n"
        f"📞 {raw}\n\n"
        "Подтвердить запись?"
    )
    await message.answer(
        summary,
        reply_markup=booking_confirm_keyboard(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "book:confirm_no")
async def cb_confirm_no(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    uid = callback.from_user.id if callback.from_user else 0
    await callback.message.edit_text(
        "Запись отменена. Выберите действие:",
        reply_markup=main_menu_keyboard(uid),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "book:confirm_yes")
async def cb_confirm_yes(callback: CallbackQuery, state: FSMContext) -> None:
    if await state.get_state() != BookingStates.confirming.state:
        await callback.answer()
        return
    data = await state.get_data()
    uid = callback.from_user.id if callback.from_user else 0
    slot_id = data["slot_id"]
    name = data["client_name"]
    phone = data["client_phone"]

    ok = await repo.book_slot_atomic(slot_id, uid, name, phone)
    if not ok:
        await state.clear()
        await callback.message.edit_text(
            "❌ Не удалось записаться: слот занят или у вас уже есть другая запись.\n"
            "Попробуйте выбрать другое время.",
            reply_markup=main_menu_keyboard(uid),
            parse_mode="HTML",
        )
        await callback.answer()
        return

    slot = await repo.get_slot(slot_id)
    await state.clear()

    # Напоминание за 24 часа (если ещё есть запас времени)
    sched = app_state.scheduler
    job_id = None
    if sched:
        job_id = schedule_booking_reminder(
            sched,
            callback.bot,
            slot_id,
            uid,
            slot["date"],
            slot["time"],
            TIMEZONE,
        )
        await repo.set_reminder_job_id(slot_id, job_id)

    # Уведомление администратору
    un = callback.from_user.username if callback.from_user else None
    try:
        await callback.bot.send_message(
            ADMIN_ID,
            format_new_booking_for_admin(slot, un),
            parse_mode="HTML",
        )
    except Exception:
        pass

    # Канал: расписание на день
    day_rows = await repo.get_bookings_for_date(slot["date"])
    try:
        await callback.bot.send_message(
            SCHEDULE_CHANNEL_ID,
            format_day_schedule_channel(slot["date"], day_rows),
            parse_mode="HTML",
        )
    except Exception:
        pass

    await callback.message.edit_text(
        "✅ <b>Вы успешно записаны!</b>\n\n" + format_booking_summary(slot),
        reply_markup=main_menu_keyboard(uid),
        parse_mode="HTML",
    )
    await callback.answer("Готово!")


@router.callback_query(F.data == "book:my")
async def cb_my_booking(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    uid = callback.from_user.id if callback.from_user else 0
    slot = await repo.get_active_booking_for_user(uid)
    if not slot:
        await callback.message.edit_text(
            "У вас пока нет активной записи.\n"
            "Нажмите «Записаться», чтобы выбрать дату и время.",
            reply_markup=main_menu_keyboard(uid),
            parse_mode="HTML",
        )
        await callback.answer()
        return
    kb = confirm_cancel_keyboard()
    await callback.message.edit_text(
        format_booking_summary(slot) + "\n\n❓ <b>Отменить запись?</b>",
        reply_markup=kb,
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "book:cancel_no")
async def cb_cancel_no(callback: CallbackQuery, state: FSMContext) -> None:
    uid = callback.from_user.id if callback.from_user else 0
    slot = await repo.get_active_booking_for_user(uid)
    if slot:
        await callback.message.edit_text(
            format_booking_summary(slot),
            reply_markup=main_menu_keyboard(uid),
            parse_mode="HTML",
        )
    else:
        await callback.message.edit_text(
            "Нет активной записи.",
            reply_markup=main_menu_keyboard(uid),
            parse_mode="HTML",
        )
    await callback.answer()


@router.callback_query(F.data == "book:cancel_yes")
async def cb_cancel_yes(callback: CallbackQuery, state: FSMContext) -> None:
    uid = callback.from_user.id if callback.from_user else 0
    slot = await repo.cancel_user_booking(uid)
    if not slot:
        await callback.message.edit_text(
            "Запись не найдена.",
            reply_markup=main_menu_keyboard(uid),
            parse_mode="HTML",
        )
        await callback.answer()
        return
    remove_reminder_job(app_state.scheduler, slot["id"])
    await repo.set_reminder_job_id(slot["id"], None)

    day_rows = await repo.get_bookings_for_date(slot["date"])
    try:
        await callback.bot.send_message(
            SCHEDULE_CHANNEL_ID,
            format_day_schedule_channel(slot["date"], day_rows),
            parse_mode="HTML",
        )
    except Exception:
        pass

    await callback.message.edit_text(
        "🗑 Запись отменена. Слот снова доступен для других клиентов.",
        reply_markup=main_menu_keyboard(uid),
        parse_mode="HTML",
    )
    await callback.answer()
