"""Owner-guard: бот отвечает только владельцу и не пускает чужие чаты."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from car_inspector.bot.texts import ACCESS_DENIED

LOGGER = logging.getLogger(__name__)


def is_owner(chat_id: int | None, owner_chat_id: int) -> bool:
    return chat_id == owner_chat_id


def _chat_id(event: TelegramObject) -> int | None:
    if isinstance(event, Message):
        return event.chat.id
    if isinstance(event, CallbackQuery) and event.message is not None:
        return event.message.chat.id
    return None


class OwnerOnlyMiddleware(BaseMiddleware):
    def __init__(self, owner_chat_id: int) -> None:
        self._owner_chat_id = owner_chat_id

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        chat_id = _chat_id(event)
        if not is_owner(chat_id, self._owner_chat_id):
            await self._deny(event, chat_id)
            return None
        return await handler(event, data)

    async def _deny(self, event: TelegramObject, chat_id: int | None) -> None:
        user_id = getattr(getattr(event, "from_user", None), "id", None)
        LOGGER.warning("event=access_denied chat_id=%s user_id=%s", chat_id, user_id)
        if isinstance(event, Message):
            await event.answer(ACCESS_DENIED)
        elif isinstance(event, CallbackQuery):
            await event.answer(ACCESS_DENIED, show_alert=True)
