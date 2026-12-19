"""Inline-клавиатуры для напоминаний и подтверждений."""

from __future__ import annotations

from datetime import date

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from car_inspector.bot.texts import DONE_BUTTON, DONE_BUTTON_DONE, format_date

DONE_CALLBACK_PREFIX = "done:"
CONFIRMED_CALLBACK = f"{DONE_CALLBACK_PREFIX}already"


def done_callback_data(operation_id: str) -> str:
    return f"{DONE_CALLBACK_PREFIX}{operation_id}"


def parse_done_callback(data: str | None) -> str | None:
    if not data or not data.startswith(DONE_CALLBACK_PREFIX):
        return None
    value = data[len(DONE_CALLBACK_PREFIX) :]
    return value or None


def reminder_keyboard(operation_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=DONE_BUTTON,
                    callback_data=done_callback_data(operation_id),
                )
            ]
        ]
    )


def confirmation_keyboard(day: date) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=DONE_BUTTON_DONE.format(date=format_date(day)),
                    callback_data=CONFIRMED_CALLBACK,
                )
            ]
        ]
    )
