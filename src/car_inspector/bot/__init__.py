"""Сборка aiogram-диспетчера для бота напоминаний."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from datetime import date

from aiogram import Dispatcher

from car_inspector.bot.handlers import build_router
from car_inspector.bot.middleware import OwnerOnlyMiddleware
from car_inspector.models import Operation
from car_inspector.storage import StateStore

Now = Callable[[], date]
CheckRunner = Callable[[], Awaitable[None]]


def create_dispatcher(
    owner_chat_id: int,
    operations: Sequence[Operation],
    store: StateStore,
    now: Now,
    run_check: CheckRunner | None = None,
) -> Dispatcher:
    dispatcher = Dispatcher()
    router = build_router(operations, store, now, run_check)
    router.message.outer_middleware(OwnerOnlyMiddleware(owner_chat_id))
    router.callback_query.outer_middleware(OwnerOnlyMiddleware(owner_chat_id))
    dispatcher.include_router(router)
    return dispatcher
