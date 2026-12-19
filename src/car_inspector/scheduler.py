"""Ежедневная проверка напоминаний, heartbeat и догон после простоя."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Sequence
from dataclasses import replace
from datetime import date, datetime, time, timedelta
from time import monotonic

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter, TelegramServerError
from aiogram.types import InlineKeyboardMarkup

from car_inspector.bot import texts
from car_inspector.bot.keyboards import reminder_keyboard
from car_inspector.clock import Clock
from car_inspector.models import Operation, OperationState, State
from car_inspector.reminders import due_reminders
from car_inspector.storage import StateStore

LOGGER = logging.getLogger(__name__)

HEARTBEAT_DAYS = 7
MAX_ATTEMPTS = 3


async def send_with_retry(
    bot: Bot,
    chat_id: int,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> None:
    """429 — одна повторная попытка после retry_after; 5xx — до 3 попыток."""
    attempt = 0
    while True:
        attempt += 1
        try:
            await bot.send_message(chat_id=chat_id, text=text, reply_markup=reply_markup)
            return
        except TelegramRetryAfter as exc:
            if attempt > 1:
                raise
            LOGGER.warning("event=telegram_retry_after retry_after=%s", exc.retry_after)
            await asyncio.sleep(exc.retry_after)
        except TelegramServerError:
            if attempt >= MAX_ATTEMPTS:
                raise
            delay = 2**attempt
            LOGGER.warning("event=telegram_server_error attempt=%d delay=%d", attempt, delay)
            await asyncio.sleep(delay)


class Scheduler:
    def __init__(
        self,
        bot: Bot,
        chat_id: int,
        store: StateStore,
        operations: Sequence[Operation],
        clock: Clock,
        reminder_hour: int,
    ) -> None:
        self._bot = bot
        self._chat_id = chat_id
        self._store = store
        self._operations = operations
        self._clock = clock
        self._reminder_hour = reminder_hour
        self._run_lock = asyncio.Lock()

    def now(self) -> datetime:
        return self._clock.now()

    def today(self) -> date:
        return self._clock.today()

    def seconds_until_next_run(self) -> float:
        now = self.now()
        target = datetime.combine(
            now.date(),
            time(hour=self._reminder_hour),
            tzinfo=now.tzinfo,
        )
        if target <= now:
            target += timedelta(days=1)
        return max(1.0, (target - now).total_seconds())

    async def run_once(self) -> None:
        async with self._run_lock:
            await self._run_once()

    async def _run_once(self) -> None:
        now = self.now()
        today = now.date()
        state = self._store.get()
        reminders = due_reminders(
            self._operations,
            state.operations,
            today,
            inspection_reminders=state.inspection_reminders,
        )
        for reminder in reminders:
            operation_id = reminder.operation.id
            started = monotonic()
            try:
                await send_with_retry(
                    self._bot,
                    self._chat_id,
                    texts.reminder_text(reminder.operation, reminder.due, reminder.days_left),
                    reminder_keyboard(operation_id),
                )
            except TelegramAPIError as exc:
                LOGGER.error(
                    "event=reminder_failed operation_id=%s status=error detail=%s",
                    operation_id,
                    exc,
                )
                continue

            def mark_notified(
                current: State,
                op_id: str = operation_id,
                day: date = today,
            ) -> State:
                return self._mark_notified(current, op_id, day)

            await self._store.update(mark_notified)
            LOGGER.info(
                "event=reminder_sent operation_id=%s status=ok duration_ms=%d",
                operation_id,
                int((monotonic() - started) * 1000),
            )
        await self._heartbeat(now)

    def _mark_notified(self, state: State, operation_id: str, today: date) -> State:
        current = state.operations.get(operation_id, OperationState())
        return state.with_operation(operation_id, replace(current, last_notified=today))

    async def _heartbeat(self, now: datetime) -> None:
        state = self._store.get()
        last = state.last_heartbeat_at
        if last is None:
            text = texts.HEARTBEAT_TEXT
        else:
            elapsed = now - last
            if elapsed < timedelta(days=HEARTBEAT_DAYS):
                return
            if elapsed > timedelta(days=HEARTBEAT_DAYS, hours=12):
                text = texts.HEARTBEAT_GAP_TEXT.format(last=texts.format_date(last.date()))
            else:
                text = texts.HEARTBEAT_TEXT
        try:
            await send_with_retry(self._bot, self._chat_id, text)
        except TelegramAPIError as exc:
            LOGGER.error("event=heartbeat_failed status=error detail=%s", exc)
            return
        await self._store.update(lambda current: current.with_heartbeat(now))
        LOGGER.info("event=heartbeat_sent status=ok")

    async def run_forever(self) -> None:
        try:
            await self.run_once()
        except Exception:
            LOGGER.exception("event=scheduler_start_failed")
        while True:
            delay = self.seconds_until_next_run()
            LOGGER.info("event=scheduler_wait seconds=%d", delay)
            await asyncio.sleep(delay)
            try:
                await self.run_once()
            except Exception:
                LOGGER.exception("event=scheduler_cycle_failed")
