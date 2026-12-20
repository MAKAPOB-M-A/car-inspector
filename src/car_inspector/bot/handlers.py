"""Обработчики команд и inline-кнопок бота."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable, Sequence
from datetime import date

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import BufferedInputFile, CallbackQuery, Message

from car_inspector.bot import texts
from car_inspector.bot.keyboards import (
    CONFIRMED_CALLBACK,
    DONE_CALLBACK_PREFIX,
    confirmation_keyboard,
    parse_done_callback,
)
from car_inspector.models import Operation, OperationState, State
from car_inspector.reminders import can_mark_done, mark_done
from car_inspector.storage import StateStore, StorageError

LOGGER = logging.getLogger(__name__)

Now = Callable[[], date]
CheckRunner = Callable[[], Awaitable[None]]


def _argument(text: str | None) -> str:
    if not text:
        return ""
    parts = text.split(maxsplit=1)
    return parts[1].strip() if len(parts) > 1 else ""


def build_router(
    operations: Sequence[Operation],
    store: StateStore,
    now: Now,
    run_check: CheckRunner | None = None,
) -> Router:
    router = Router(name="car_inspector")
    known_ids = {operation.id for operation in operations}

    @router.message(Command("start"))
    async def start_handler(message: Message) -> None:
        state = store.get()
        needs_seed = any(
            state.operations.get(operation.id, OperationState()).last_done is None
            for operation in operations
            if not operation.is_reference
        )
        await message.answer(texts.START_TEXT + (texts.SEED_HINT if needs_seed else ""))

    @router.message(Command("status"))
    async def status_handler(message: Message) -> None:
        for chunk in texts.status_messages(operations, store.get(), now()):
            await message.answer(chunk)

    @router.message(Command("probeg"))
    async def probeg_handler(message: Message) -> None:
        raw = _argument(message.text)
        if not raw:
            state = store.get()
            await message.answer(
                texts.PROBEG_CURRENT.format(value=texts.mileage_value_text(state.mileage))
            )
            return
        try:
            value = int(raw)
        except ValueError:
            await message.answer(texts.PROBEG_INVALID)
            return
        if value < 0:
            await message.answer(texts.PROBEG_INVALID)
            return
        await store.update(lambda state: state.with_mileage(value))
        await message.answer(texts.PROBEG_SAVED.format(value=texts.mileage_value_text(value)))

    @router.message(Command("checks"))
    async def checks_handler(message: Message) -> None:
        raw = _argument(message.text)
        if not raw:
            enabled = store.get().inspection_reminders
            await message.answer(
                texts.CHECKS_CURRENT.format(value=texts.checks_value_text(enabled))
            )
            return
        mode = raw.lower()
        if mode not in {"on", "off"}:
            await message.answer(texts.CHECKS_INVALID)
            return
        enabled = mode == "on"
        await store.update(lambda state: state.with_flag(enabled))
        template = texts.CHECKS_ENABLED if enabled else texts.CHECKS_DISABLED
        await message.answer(template.format(effect=texts.checks_effect_text(enabled)))

    @router.message(Command("check"))
    async def check_handler(message: Message) -> None:
        if run_check is None:
            await message.answer(texts.CHECK_UNAVAILABLE)
            return
        await run_check()
        await message.answer(texts.CHECK_DONE)

    @router.message(Command("dump"))
    async def dump_handler(message: Message) -> None:
        try:
            payload = store.snapshot()
        except StorageError as exc:
            LOGGER.error("event=state_dump_failed detail=%s", exc)
            await message.answer(texts.DUMP_ERROR)
            return
        await message.answer_document(
            BufferedInputFile(payload, filename=texts.DUMP_FILENAME),
            caption=texts.DUMP_CAPTION.format(date=texts.format_date(now())),
        )

    @router.callback_query(F.data.startswith(DONE_CALLBACK_PREFIX))
    async def done_handler(query: CallbackQuery) -> None:
        operation_id = parse_done_callback(query.data)
        if operation_id == CONFIRMED_CALLBACK.removeprefix(DONE_CALLBACK_PREFIX):
            await query.answer(texts.DONE_ALREADY, show_alert=True)
            return
        if operation_id is None or operation_id not in known_ids:
            await query.answer(texts.UNKNOWN_OPERATION, show_alert=True)
            return
        today = now()
        marked = False

        def mutate(state: State) -> State:
            nonlocal marked
            current = state.operations.get(operation_id, OperationState())
            if not can_mark_done(current, today):
                return state
            marked = True
            return state.with_operation(operation_id, mark_done(current, today))

        await store.update(mutate)
        if not marked:
            await query.answer(texts.DONE_ALREADY, show_alert=True)
            return
        await query.answer(texts.DONE_OK)
        if isinstance(query.message, Message):
            await query.message.edit_reply_markup(reply_markup=confirmation_keyboard(today))

    return router
