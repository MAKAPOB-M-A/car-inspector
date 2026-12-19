"""Расчёт сроков следующего ТО и решение «слать ли напоминание».

Все функции чистые: текущая дата передаётся параметром, системные часы
внутри не вызываются.
"""

from __future__ import annotations

from calendar import monthrange
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, timedelta

from car_inspector.models import Operation, OperationState

DAYS_PER_MONTH = 30.4375
LEAD_SHARE = 0.10
REPEAT_DAYS = 7


@dataclass(frozen=True)
class Reminder:
    operation: Operation
    due: date
    days_left: int


def add_months(value: date, months: int) -> date:
    """Сдвигает дату на месяцы, прижимая день к концу целевого месяца."""
    month_index = value.month - 1 + months
    year = value.year + month_index // 12
    month = month_index % 12 + 1
    last_day = monthrange(year, month)[1]
    return date(year, month, min(value.day, last_day))


def lead_days(interval_months: int) -> int:
    """Сколько дней до срока начинается окно напоминания (10% интервала)."""
    return round(interval_months * DAYS_PER_MONTH * LEAD_SHARE)


def due_date(operation: Operation, last_done: date | None) -> date | None:
    if operation.interval_months is None or last_done is None:
        return None
    return add_months(last_done, operation.interval_months)


def lead_date(operation: Operation, last_done: date | None) -> date | None:
    due = due_date(operation, last_done)
    if due is None or operation.interval_months is None:
        return None
    return due - timedelta(days=lead_days(operation.interval_months))


def _reminder_active(
    state: OperationState,
    lead: date,
    today: date,
) -> bool:
    if today < lead:
        return False
    if state.last_notified is None:
        return True
    return (today - state.last_notified).days > REPEAT_DAYS


def due_reminders(
    operations: Iterable[Operation],
    states: Mapping[str, OperationState],
    today: date,
    *,
    inspection_reminders: bool = True,
) -> list[Reminder]:
    """Операции, по которым сегодня нужно отправить напоминание."""
    pending: list[Reminder] = []
    for operation in operations:
        if operation.interval_months is None:
            continue
        if operation.kind == "inspect" and not inspection_reminders:
            continue
        state = states.get(operation.id, OperationState())
        due = due_date(operation, state.last_done)
        lead = lead_date(operation, state.last_done)
        if due is None or lead is None:
            continue
        if not _reminder_active(state, lead, today):
            continue
        pending.append(Reminder(operation=operation, due=due, days_left=(due - today).days))
    return pending


def can_mark_done(state: OperationState, today: date) -> bool:
    """Отметка «Сделал» идемпотентна в течение дня."""
    return state.last_done != today


def mark_done(state: OperationState, today: date) -> OperationState:
    return OperationState(last_done=today, last_notified=None)
