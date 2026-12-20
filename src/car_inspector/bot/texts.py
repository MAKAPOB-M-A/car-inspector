"""Русские пользовательские строки и форматирование ответов бота."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from car_inspector.models import Operation, OperationState, State
from car_inspector.reminders import due_date

DATE_FORMAT = "%d.%m.%Y"
MAX_MESSAGE_CHARS = 4000

ACTION_INSPECT = "Проверить"
ACTION_REPLACE = "Заменить"

ACCESS_DENIED = "Доступ запрещён."

GROUP_TITLES: dict[str, str] = {
    "engine": "Основные компоненты двигателя",
    "ignition": "Система зажигания",
    "fuel": "Топливная система",
    "chassis": "Шасси и кузов",
}

START_TEXT = (
    "Бот напоминаний о плановом ТО.\n\n"
    "Команды:\n"
    "/status — все операции и сроки\n"
    "/probeg <км> — сохранить пробег\n"
    "/checks on|off — напоминания о проверках\n"
    "/check — внеплановая проверка\n"
    "/dump — скачать state.json"
)

SEED_HINT = (
    "\n\nЕсть операции без даты последнего выполнения. "
    "Заполните data/seed.json и запустите python -m car_inspector --reseed."
)

STATUS_HEADER = "Статус на {date}"
REFERENCES_TITLE = "Справочно, без напоминаний"
NO_DATE = "дата не задана"
STATUS_ITEM = "• {action}: {title} — {due}, {left}"
STATUS_ITEM_NO_DATE = "• {action}: {title} — {missing}"
STATUS_REFERENCE_ITEM = "• {action}: {title}"

PROBEG_CURRENT = "Пробег: {value}."
PROBEG_SAVED = "Пробег сохранён: {value}."
PROBEG_INVALID = "Укажите пробег целым числом не меньше 0: /probeg 123456."

CHECKS_CURRENT = "Напоминания о проверках: {value}."
CHECKS_ENABLED = "Напоминания о проверках включены. {effect}"
CHECKS_DISABLED = "Напоминания о проверках выключены. {effect}"
CHECKS_EFFECT_ON = "Будут напоминать и проверки, и замены."
CHECKS_EFFECT_OFF = "Будут напоминать только операции-замены."
CHECKS_INVALID = "Используйте /checks on или /checks off."

CHECK_DONE = "Внеплановая проверка завершена."
CHECK_UNAVAILABLE = "Планировщик ещё не подключён."

DUMP_FILENAME = "state.json"
DUMP_CAPTION = "Дамп state.json на {date}."
DUMP_ERROR = "Не удалось прочитать state.json. Подробности в логе бота."

HEARTBEAT_TEXT = "Бот работает."
HEARTBEAT_GAP_TEXT = "Бот работает после простоя. Последнее подтверждение: {last}."

REMINDER_TEXT = "Напоминание: {title}\nДействие: {action}\nСрок: {due} — {left}"

DONE_OK = "Отмечено."
DONE_ALREADY = "Уже отмечено сегодня."
UNKNOWN_OPERATION = "Неизвестная операция."

DONE_BUTTON = "Сделал"
DONE_BUTTON_DONE = "Отмечено: {date}"

DAYS_LEFT = "через {days} дн."
DAYS_OVERDUE = "просрочено на {days} дн."
DAYS_TODAY = "срок сегодня"

MILEAGE_NOT_SET = "не задан"
MILEAGE_VALUE = "{value} км"
CHECKS_ON = "включены"
CHECKS_OFF = "выключены"


def format_date(value: date) -> str:
    return value.strftime(DATE_FORMAT)


def action_label(operation: Operation) -> str:
    return ACTION_INSPECT if operation.kind == "inspect" else ACTION_REPLACE


def days_left_text(days_left: int) -> str:
    if days_left > 0:
        return DAYS_LEFT.format(days=days_left)
    if days_left < 0:
        return DAYS_OVERDUE.format(days=-days_left)
    return DAYS_TODAY


def mileage_value_text(mileage: int | None) -> str:
    if mileage is None:
        return MILEAGE_NOT_SET
    return MILEAGE_VALUE.format(value=mileage)


def checks_value_text(enabled: bool) -> str:
    return CHECKS_ON if enabled else CHECKS_OFF


def checks_effect_text(enabled: bool) -> str:
    return CHECKS_EFFECT_ON if enabled else CHECKS_EFFECT_OFF


def reminder_text(operation: Operation, due: date, days_left: int) -> str:
    return REMINDER_TEXT.format(
        title=operation.title,
        action=action_label(operation),
        due=format_date(due),
        left=days_left_text(days_left),
    )


def _operation_line(operation: Operation, state: State, today: date) -> str:
    operation_state = state.operations.get(operation.id, OperationState())
    due = due_date(operation, operation_state.last_done)
    if due is None:
        return STATUS_ITEM_NO_DATE.format(
            action=action_label(operation),
            title=operation.title,
            missing=NO_DATE,
        )
    return STATUS_ITEM.format(
        action=action_label(operation),
        title=operation.title,
        due=format_date(due),
        left=days_left_text((due - today).days),
    )


def _sort_key(operation: Operation, state: State) -> tuple[bool, date, str]:
    operation_state = state.operations.get(operation.id, OperationState())
    due = due_date(operation, operation_state.last_done)
    return (due is None, due or date.max, operation.id)


def _pack_blocks(header: str, blocks: Sequence[str]) -> list[str]:
    messages: list[str] = []
    current = header
    for block in blocks:
        candidate = f"{current}\n\n{block}"
        if len(candidate) > MAX_MESSAGE_CHARS and current != header:
            messages.append(current)
            current = block
        else:
            current = candidate
    messages.append(current)
    return messages


def status_messages(operations: Sequence[Operation], state: State, today: date) -> list[str]:
    grouped: dict[str, list[Operation]] = {group: [] for group in GROUP_TITLES}
    references: list[Operation] = []
    for operation in operations:
        if operation.is_reference:
            references.append(operation)
        else:
            grouped[operation.group].append(operation)
    blocks: list[str] = []
    for group, title in GROUP_TITLES.items():
        items = sorted(grouped[group], key=lambda operation: _sort_key(operation, state))
        if not items:
            continue
        lines = [title] + [_operation_line(operation, state, today) for operation in items]
        blocks.append("\n".join(lines))
    if references:
        lines = [REFERENCES_TITLE] + [
            STATUS_REFERENCE_ITEM.format(
                action=action_label(operation),
                title=operation.title,
            )
            for operation in references
        ]
        blocks.append("\n".join(lines))
    return _pack_blocks(STATUS_HEADER.format(date=format_date(today)), blocks)
