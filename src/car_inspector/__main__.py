"""Точка входа: `python -m car_inspector`."""

from __future__ import annotations

import argparse
import asyncio
import io
import logging
import signal
import sys
from collections.abc import Sequence
from datetime import date

from aiogram import Bot

from car_inspector.bot import create_dispatcher
from car_inspector.bot.texts import action_label
from car_inspector.clock import Clock, ClockError, FixedClock, build_clock, validate_clock_args
from car_inspector.config import Config, ConfigError, load_config
from car_inspector.models import Operation, OperationState, State
from car_inspector.reminders import due_date, lead_date
from car_inspector.schedule import ScheduleError, load_schedule, load_seed
from car_inspector.scheduler import Scheduler
from car_inspector.storage import StateStore, StorageError, load_or_init, reseed

LOGGER = logging.getLogger("car_inspector")

EXIT_CONFIG_ERROR = 2
EXIT_STARTUP_ERROR = 3
DATE_FORMAT = "%d.%m.%Y"


def setup_logging() -> None:
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def _shutdown_signals() -> tuple[signal.Signals, ...]:
    found: list[signal.Signals] = [signal.SIGTERM, signal.SIGINT]
    sigbreak = getattr(signal, "SIGBREAK", None)
    if sigbreak is not None:
        found.append(sigbreak)
    return tuple(found)


def _install_signal_handlers(loop: asyncio.AbstractEventLoop, stop: asyncio.Event) -> None:
    def _request_stop(*_: object) -> None:
        loop.call_soon_threadsafe(stop.set)

    for sig in _shutdown_signals():
        try:
            loop.add_signal_handler(sig, stop.set)
        except (NotImplementedError, RuntimeError):
            signal.signal(sig, _request_stop)


async def run(
    config: Config,
    operations: Sequence[Operation],
    store: StateStore,
    clock: Clock,
) -> None:
    bot = Bot(token=config.telegram_bot_token)
    scheduler = Scheduler(
        bot=bot,
        chat_id=config.owner_chat_id,
        store=store,
        operations=operations,
        clock=clock,
        reminder_hour=config.reminder_hour,
    )
    dispatcher = create_dispatcher(
        config.owner_chat_id,
        operations,
        store,
        clock.today,
        scheduler.run_once,
    )
    stop = asyncio.Event()
    _install_signal_handlers(asyncio.get_running_loop(), stop)
    LOGGER.info(
        "event=started tz=%s reminder_hour=%d",
        config.timezone.key,
        config.reminder_hour,
    )
    polling = asyncio.create_task(dispatcher.start_polling(bot, handle_signals=False))
    scheduler_task = asyncio.create_task(scheduler.run_forever())

    def _polling_done(task: asyncio.Task[None]) -> None:
        if task.cancelled():
            return
        LOGGER.error("event=polling_failed detail=%s", task.exception())
        stop.set()

    polling.add_done_callback(_polling_done)
    await stop.wait()
    LOGGER.info("event=stopping")
    polling.cancel()
    scheduler_task.cancel()
    await asyncio.gather(polling, scheduler_task, return_exceptions=True)
    await bot.session.close()
    LOGGER.info("event=stopped")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="car_inspector",
        description="Напоминания о плановом ТО автомобиля в Telegram.",
    )
    parser.add_argument(
        "--reseed",
        action="store_true",
        help="Пересоздать data/state.json из data/seed.json и выйти.",
    )
    parser.add_argument(
        "--selfcheck",
        action="store_true",
        help="Напечатать сроки по всем операциям и выйти.",
    )
    parser.add_argument(
        "--today",
        metavar="ГГГГ-ММ-ДД",
        help="Отладочный режим: считать текущей эту дату (время — REMINDER_HOUR в TZ).",
    )
    parser.add_argument(
        "--now",
        metavar="ГГГГ-ММ-ДДTЧЧ:ММ",
        help="Отладочный режим: считать текущим этот момент.",
    )
    return parser


def _format_date(value: date | None) -> str:
    return value.strftime(DATE_FORMAT) if value else "—"


def _print_selfcheck(operations: Sequence[Operation], state: State, today: date) -> None:
    for operation in operations:
        operation_state = state.operations.get(operation.id, OperationState())
        due = due_date(operation, operation_state.last_done)
        lead = lead_date(operation, operation_state.last_done)
        if operation.is_reference:
            print(
                f"{operation.id}: {action_label(operation)} — {operation.title} — "
                "справочно, без напоминаний"
            )
        elif due is None or lead is None:
            print(f"{operation.id}: {action_label(operation)} — {operation.title} — дата не задана")
        else:
            left = (due - today).days
            print(
                f"{operation.id}: {action_label(operation)} — {operation.title} — последнее "
                f"{_format_date(operation_state.last_done)}; срок {_format_date(due)}; "
                f"напоминание с {_format_date(lead)}; осталось {left} дн."
            )


def main(argv: Sequence[str] | None = None) -> int:
    setup_logging()
    args = build_parser().parse_args(argv)
    try:
        validate_clock_args(args.today, args.now)
    except ClockError as exc:
        LOGGER.error("event=config_error detail=%s", exc)
        return EXIT_CONFIG_ERROR
    try:
        config = load_config()
    except ConfigError as exc:
        LOGGER.error("event=config_error detail=%s", exc)
        return EXIT_CONFIG_ERROR
    try:
        clock = build_clock(args.today, args.now, config.timezone, config.reminder_hour)
    except ClockError as exc:
        LOGGER.error("event=config_error detail=%s", exc)
        return EXIT_CONFIG_ERROR
    if isinstance(clock, FixedClock):
        LOGGER.info("event=debug_clock now=%s", clock.now().isoformat(timespec="seconds"))
    try:
        operations = load_schedule(config.schedule_path)
        seed = load_seed(
            config.seed_path,
            known_ids={operation.id for operation in operations},
        )
        if args.reseed:
            reseed(config.state_path, operations, seed)
            LOGGER.info("event=state_reseeded path=%s", config.state_path)
        else:
            load_or_init(config.state_path, operations, seed)
    except (ScheduleError, StorageError) as exc:
        LOGGER.error("event=startup_error detail=%s", exc)
        return EXIT_STARTUP_ERROR
    store = StateStore(config.state_path, operations, seed)
    if args.selfcheck:
        _print_selfcheck(operations, store.get(), clock.today())
        return 0
    if args.reseed:
        return 0
    try:
        asyncio.run(run(config, operations, store, clock))
    except KeyboardInterrupt:
        LOGGER.info("event=interrupted")
    return 0


if __name__ == "__main__":
    sys.exit(main())
