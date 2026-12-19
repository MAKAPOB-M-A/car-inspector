"""Часы процесса: системное время или фиксированный момент для отладки."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Protocol
from zoneinfo import ZoneInfo


class ClockError(Exception):
    """Некорректные --today/--now; текст безопасен для показа."""


class Clock(Protocol):
    def now(self) -> datetime: ...

    def today(self) -> date: ...


@dataclass(frozen=True)
class SystemClock:
    timezone: ZoneInfo

    def now(self) -> datetime:
        return datetime.now(self.timezone)

    def today(self) -> date:
        return self.now().date()


@dataclass(frozen=True)
class FixedClock:
    moment: datetime

    def now(self) -> datetime:
        return self.moment

    def today(self) -> date:
        return self.moment.date()


def _parse_day(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ClockError(f"--today: ожидается дата ГГГГ-ММ-ДД, получено {value!r}.") from None


def _parse_moment(value: str) -> datetime:
    if "T" not in value:
        raise ClockError(f"--now: ожидается момент ГГГГ-ММ-ДДTЧЧ:ММ, получено {value!r}.")
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        raise ClockError(
            f"--now: некорректный момент {value!r}, ожидается ГГГГ-ММ-ДДTЧЧ:ММ[:СС]."
        ) from None


def parse_today(value: str, timezone: ZoneInfo, reminder_hour: int) -> FixedClock:
    day = _parse_day(value)
    moment = datetime.combine(day, time(hour=reminder_hour), tzinfo=timezone)
    return FixedClock(moment)


def parse_now(value: str, timezone: ZoneInfo) -> FixedClock:
    moment = _parse_moment(value)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone)
    else:
        moment = moment.astimezone(timezone)
    return FixedClock(moment)


def validate_clock_args(today: str | None, now: str | None) -> None:
    """Проверяет конфликт и синтаксис флагов, не требуя конфигурации."""
    if today is not None and now is not None:
        raise ClockError("--today и --now нельзя использовать вместе.")
    if today is not None:
        _parse_day(today)
    if now is not None:
        _parse_moment(now)


def build_clock(
    today: str | None,
    now: str | None,
    timezone: ZoneInfo,
    reminder_hour: int,
) -> Clock:
    validate_clock_args(today, now)
    if today is not None:
        return parse_today(today, timezone, reminder_hour)
    if now is not None:
        return parse_now(now, timezone)
    return SystemClock(timezone)
