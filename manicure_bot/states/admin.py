# -*- coding: utf-8 -*-
"""FSM: действия администратора."""
from aiogram.fsm.state import State, StatesGroup


class AdminStates(StatesGroup):
    """Подменю админки через отдельные состояния выбора даты/слота."""

    # Добавить рабочий день — ждём выбор даты в календаре
    add_work_day = State()
    # Добавить слот: дата → время (кнопки)
    add_slot_date = State()
    add_slot_time = State()
    # Удалить слот: сначала дата
    remove_slot_date = State()
    remove_slot_pick = State()
    # Отмена записи клиента — список кнопок
    cancel_booking_pick = State()
    # Закрыть день
    close_day_pick = State()
    # Просмотр расписания на дату
    view_schedule_pick = State()
