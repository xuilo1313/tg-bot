# -*- coding: utf-8 -*-
"""FSM: запись клиента на приём."""
from aiogram.fsm.state import State, StatesGroup


class BookingStates(StatesGroup):
    """Пошаговая запись: дата → время → имя → телефон → подтверждение."""

    choosing_date = State()
    choosing_time = State()
    entering_name = State()
    entering_phone = State()
    confirming = State()
