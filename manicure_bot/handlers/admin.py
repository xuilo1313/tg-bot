# -*- coding: utf-8 -*-
"""
Админ-панель: только ADMIN_ID. Inline-кнопки + FSM для пошаговых сценариев.
"""
from __future__ import annotations

import datetime as dt

from aiogram import F, Router
from aiogram.filters import BaseFilter, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from config import ADMIN_ID, SCHEDULE_CHANNEL_ID
from database import repository as repo
from keyboards.calendar import calendar_keyboard, month_bounds
from keyboards.common import (
    admin_cancel_booking_keyboard,
    admin_menu_keyboard,
    admin_slot_remove_keyboard,
    admin_slot_times_keyboard,
    main_menu_keyboard,
)
from states.admin import AdminStates
from utils import app_state
from utils.formatting import format_day_schedule_channel
from utils.scheduler_manager import remove_reminder_job

router = Router(name="admin")


class IsAdmin(BaseFilter):
    """Доступ только для ID администратора из config."""

    async def __call__(self, event: CallbackQuery | Message) -> bool:
        u = event.from_user
        return bool(u and u.id == ADMIN_ID)


router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


@router.callback_query(F.data == "admin:menu")
async def cb_admin_menu(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text(
        "⚙️ <b>Админ-панель</b>\nВыберите действие:",
        reply_markup=admin_menu_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "admin:back")
async def cb_admin_back(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    uid = callback.from_user.id if callback.from_user else 0
    await callback.message.edit_text(
        "🏠 <b>Главное меню</b>",
        reply_markup=main_menu_keyboard(uid),
        parse_mode="HTML",
    )
    await callback.answer()


# --- Добавить рабочий день ---
@router.callback_query(F.data == "admin:aw")
async def cb_add_work_day(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminStates.add_work_day)
    today = dt.date.today()
    kb = await calendar_keyboard(today.year, today.month, mode="admin_work")
    await callback.message.edit_text(
        "➕ <b>Добавить рабочий день</b>\n"
        "Выберите дату в пределах месяца вперёд:",
        reply_markup=kb,
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(StateFilter(AdminStates.add_work_day), F.data.startswith("acal:"))
async def cb_acal(callback: CallbackQuery, state: FSMContext) -> None:
    parts = callback.data.split(":")
    if parts[1] == "ignore":
        await callback.answer()
        return
    if parts[1] == "m":
        y, m = int(parts[2]), int(parts[3])
        kb = await calendar_keyboard(y, m, mode="admin_work")
        await callback.message.edit_reply_markup(reply_markup=kb)
        await callback.answer()
        return
    if parts[1] == "d":
        date_iso = parts[2]
        await repo.add_work_day(date_iso)
        await state.clear()
        await callback.message.edit_text(
            f"✅ Дата <b>{date_iso}</b> добавлена как рабочий день.\n"
            "Добавьте временные слоты через «Слот времени».",
            reply_markup=admin_menu_keyboard(),
            parse_mode="HTML",
        )
        await callback.answer("Сохранено")
        return
    await callback.answer()


# --- Добавить слот ---
@router.callback_query(F.data == "admin:as")
async def cb_add_slot(callback: CallbackQuery, state: FSMContext) -> None:
    d0, d1 = month_bounds(dt.date.today(), 30)
    allowed = await repo.list_work_days_in_range(d0, d1)
    if not allowed:
        await callback.answer("Сначала добавьте хотя бы один рабочий день.", show_alert=True)
        return
    await state.set_state(AdminStates.add_slot_date)
    today = dt.date.today()
    kb = await calendar_keyboard(
        today.year,
        today.month,
        mode="admin_slot",
        allowed_dates=allowed,
    )
    await callback.message.edit_text(
        "➕ <b>Добавить слот</b>\nВыберите дату (только рабочие дни):",
        reply_markup=kb,
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(StateFilter(AdminStates.add_slot_date), F.data.startswith("scal:"))
async def cb_scal(callback: CallbackQuery, state: FSMContext) -> None:
    d0, d1 = month_bounds(dt.date.today(), 30)
    allowed = await repo.list_work_days_in_range(d0, d1)
    parts = callback.data.split(":")
    if parts[1] == "ignore":
        await callback.answer()
        return
    if parts[1] == "m":
        y, m = int(parts[2]), int(parts[3])
        kb = await calendar_keyboard(y, m, mode="admin_slot", allowed_dates=allowed)
        await callback.message.edit_reply_markup(reply_markup=kb)
        await callback.answer()
        return
    if parts[1] == "d":
        date_iso = parts[2]
        if date_iso not in allowed:
            await callback.answer("Этот день не рабочий.", show_alert=True)
            return
        await state.set_state(AdminStates.add_slot_time)
        await state.update_data(admin_slot_date=date_iso)
        kb = admin_slot_times_keyboard(date_iso)
        await callback.message.edit_text(
            f"Выберите время для слота на <b>{date_iso}</b>:",
            reply_markup=kb,
            parse_mode="HTML",
        )
        await callback.answer()
        return
    await callback.answer()


@router.callback_query(StateFilter(AdminStates.add_slot_time), F.data.startswith("ast|"))
async def cb_ast(callback: CallbackQuery, state: FSMContext) -> None:
    # ast|YYYY-MM-DD|HHMM
    seg = callback.data.split("|")
    if len(seg) != 3:
        await callback.answer()
        return
    date_iso, hhmm = seg[1], seg[2]
    if len(hhmm) != 4:
        await callback.answer()
        return
    time_str = f"{hhmm[:2]}:{hhmm[2:]}"
    new_id = await repo.add_slot(date_iso, time_str)
    await state.clear()
    if new_id is None:
        await callback.message.edit_text(
            f"⚠️ Слот <b>{date_iso} {time_str}</b> уже существует.",
            reply_markup=admin_menu_keyboard(),
            parse_mode="HTML",
        )
    else:
        await callback.message.edit_text(
            f"✅ Добавлен слот <b>{date_iso} {time_str}</b>.",
            reply_markup=admin_menu_keyboard(),
            parse_mode="HTML",
        )
    await callback.answer()


# --- Удалить слот ---
@router.callback_query(F.data == "admin:rs")
async def cb_remove_slot(callback: CallbackQuery, state: FSMContext) -> None:
    d0, d1 = month_bounds(dt.date.today(), 30)
    allowed = await repo.list_dates_with_slots(d0, d1)
    if not allowed:
        await callback.answer("Нет слотов для удаления.", show_alert=True)
        return
    await state.set_state(AdminStates.remove_slot_date)
    today = dt.date.today()
    kb = await calendar_keyboard(
        today.year,
        today.month,
        mode="admin_slot",
        allowed_dates=allowed,
    )
    await callback.message.edit_text(
        "➖ <b>Удалить слот</b>\nВыберите дату:",
        reply_markup=kb,
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(StateFilter(AdminStates.remove_slot_date), F.data.startswith("scal:"))
async def cb_rscal(callback: CallbackQuery, state: FSMContext) -> None:
    """Тот же префикс scal для выбора даты при удалении — отдельное состояние."""
    d0, d1 = month_bounds(dt.date.today(), 30)
    allowed = await repo.list_dates_with_slots(d0, d1)
    parts = callback.data.split(":")
    if parts[1] == "ignore":
        await callback.answer()
        return
    if parts[1] == "m":
        y, m = int(parts[2]), int(parts[3])
        kb = await calendar_keyboard(y, m, mode="admin_slot", allowed_dates=allowed)
        await callback.message.edit_reply_markup(reply_markup=kb)
        await callback.answer()
        return
    if parts[1] == "d":
        date_iso = parts[2]
        slots = await repo.list_slots_for_date_admin(date_iso)
        if not slots:
            await callback.answer("На эту дату нет слотов.", show_alert=True)
            return
        await state.set_state(AdminStates.remove_slot_pick)
        await state.update_data(rs_date=date_iso)
        kb = admin_slot_remove_keyboard(slots)
        await callback.message.edit_text(
            f"Слоты на <b>{date_iso}</b> (🔒 — занято клиентом):",
            reply_markup=kb,
            parse_mode="HTML",
        )
        await callback.answer()
        return
    await callback.answer()


@router.callback_query(StateFilter(AdminStates.remove_slot_pick), F.data.startswith("rsid:"))
async def cb_rsid(callback: CallbackQuery, state: FSMContext) -> None:
    sid = int(callback.data.split(":")[1])
    ok, msg = await repo.delete_slot(sid)
    await state.clear()
    await callback.message.edit_text(
        msg,
        reply_markup=admin_menu_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer("Готово" if ok else "Ошибка", show_alert=not ok)


# --- Отмена записи клиента ---
@router.callback_query(F.data == "admin:cb")
async def cb_cancel_booking_menu(callback: CallbackQuery, state: FSMContext) -> None:
    rows = await repo.list_future_bookings_summary()
    if not rows:
        await callback.answer("Нет предстоящих записей.", show_alert=True)
        return
    await state.set_state(AdminStates.cancel_booking_pick)
    kb = admin_cancel_booking_keyboard(rows)
    await callback.message.edit_text(
        "❌ <b>Отменить запись</b>\nВыберите запись:",
        reply_markup=kb,
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(StateFilter(AdminStates.cancel_booking_pick), F.data.startswith("cbid:"))
async def cb_cbid(callback: CallbackQuery, state: FSMContext) -> None:
    sid = int(callback.data.split(":")[1])
    slot = await repo.cancel_booking_by_slot_id(sid)
    await state.clear()
    if not slot:
        await callback.message.edit_text(
            "Запись не найдена или уже свободна.",
            reply_markup=admin_menu_keyboard(),
            parse_mode="HTML",
        )
        await callback.answer()
        return
    remove_reminder_job(app_state.scheduler, sid)
    await repo.set_reminder_job_id(sid, None)
    uid = slot["user_id"]
    try:
        await callback.bot.send_message(
            uid,
            "⚠️ Ваша запись была <b>отменена администратором</b>.\n"
            f"Дата: {slot['date']}, время: {slot['time']}.",
            parse_mode="HTML",
        )
    except Exception:
        pass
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
        f"✅ Запись отменена: {slot['date']} {slot['time']}",
        reply_markup=admin_menu_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()


# --- Закрыть день ---
@router.callback_query(F.data == "admin:cd")
async def cb_close_day(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminStates.close_day_pick)
    today = dt.date.today()
    kb = await calendar_keyboard(today.year, today.month, mode="admin_close")
    await callback.message.edit_text(
        "🚫 <b>Закрыть день</b>\n"
        "Выбранная дата станет недоступна для записи (слоты скрыты).",
        reply_markup=kb,
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(StateFilter(AdminStates.close_day_pick), F.data.startswith("xcal:"))
async def cb_xcal(callback: CallbackQuery, state: FSMContext) -> None:
    parts = callback.data.split(":")
    if parts[1] == "ignore":
        await callback.answer()
        return
    if parts[1] == "m":
        y, m = int(parts[2]), int(parts[3])
        kb = await calendar_keyboard(y, m, mode="admin_close")
        await callback.message.edit_reply_markup(reply_markup=kb)
        await callback.answer()
        return
    if parts[1] == "d":
        date_iso = parts[2]
        await repo.close_day(date_iso)
        await state.clear()
        await callback.message.edit_text(
            f"🚫 День <b>{date_iso}</b> закрыт для онлайн-записи.",
            reply_markup=admin_menu_keyboard(),
            parse_mode="HTML",
        )
        await callback.answer("Сохранено")
        return
    await callback.answer()


# --- Просмотр расписания ---
@router.callback_query(F.data == "admin:vs")
async def cb_view_schedule(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminStates.view_schedule_pick)
    today = dt.date.today()
    kb = await calendar_keyboard(today.year, today.month, mode="admin_view")
    await callback.message.edit_text(
        "👁 <b>Расписание на дату</b>\nВыберите день:",
        reply_markup=kb,
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(StateFilter(AdminStates.view_schedule_pick), F.data.startswith("vcal:"))
async def cb_vcal(callback: CallbackQuery, state: FSMContext) -> None:
    parts = callback.data.split(":")
    if parts[1] == "ignore":
        await callback.answer()
        return
    if parts[1] == "m":
        y, m = int(parts[2]), int(parts[3])
        kb = await calendar_keyboard(y, m, mode="admin_view")
        await callback.message.edit_reply_markup(reply_markup=kb)
        await callback.answer()
        return
    if parts[1] == "d":
        date_iso = parts[2]
        await state.clear()
        slots = await repo.list_slots_for_date_admin(date_iso)
        lines = [f"📆 <b>{date_iso}</b>\n"]
        if not slots:
            lines.append("<i>Нет слотов.</i>")
        else:
            for s in slots:
                st = "🟢 свободно" if s["user_id"] is None else "🔴 занято"
                who = ""
                if s["user_id"]:
                    who = f" — {s.get('client_name') or ''} ({s['user_id']})"
                lines.append(f"• {s['time']} {st}{who}")
        await callback.message.edit_text(
            "\n".join(lines),
            reply_markup=admin_menu_keyboard(),
            parse_mode="HTML",
        )
        await callback.answer()
        return
    await callback.answer()


# Сообщения от админа вне сценариев — игнор с подсказкой
@router.message(IsAdmin(), F.text)
async def admin_text_fallback(message: Message, state: FSMContext) -> None:
    if await state.get_state() is None:
        await message.answer(
            "Используйте /start и кнопку «Админ-панель».",
            parse_mode="HTML",
        )
