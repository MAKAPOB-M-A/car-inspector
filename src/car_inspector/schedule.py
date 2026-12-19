"""Загрузка и валидация регламента и начального сида."""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import Any, get_args

from car_inspector.models import Group, Operation, OperationKind, Seed

ID_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")
KINDS: set[str] = set(get_args(OperationKind))
GROUPS: set[str] = set(get_args(Group))


class ScheduleError(Exception):
    """Файл регламента или сида не читается или нарушает схему."""


def _read_json(path: Path) -> Any:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ScheduleError(f"{path}: файл не читается ({exc.strerror}).") from None
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise ScheduleError(
            f"{path}: некорректный JSON — {exc.msg} (строка {exc.lineno}, колонка {exc.colno})."
        ) from None


def _parse_operation(path: Path, raw: Any) -> Operation:
    if not isinstance(raw, dict):
        raise ScheduleError(f"{path}: каждая запись должна быть объектом.")
    ident = raw.get("id")
    if not isinstance(ident, str) or not ID_PATTERN.fullmatch(ident):
        raise ScheduleError(f"{path}: некорректный id {ident!r}, ожидается snake_case.")
    title = raw.get("title")
    if not isinstance(title, str) or not title.strip():
        raise ScheduleError(f"{path}: запись {ident!r}: пустой title.")
    group = raw.get("group")
    if group not in GROUPS:
        raise ScheduleError(f"{path}: запись {ident!r}: неизвестная группа {group!r}.")
    kind = raw.get("kind")
    if kind not in KINDS:
        raise ScheduleError(f"{path}: запись {ident!r}: kind должен быть inspect или replace.")
    if "interval_months" not in raw:
        raise ScheduleError(f"{path}: запись {ident!r}: отсутствует interval_months.")
    interval = raw["interval_months"]
    if interval is not None and (isinstance(interval, bool) or not isinstance(interval, int)):
        raise ScheduleError(
            f"{path}: запись {ident!r}: interval_months должен быть целым числом или null."
        )
    if interval is not None and interval <= 0:
        raise ScheduleError(f"{path}: запись {ident!r}: interval_months должен быть больше нуля.")
    source_row = raw.get("source_row")
    if source_row is not None and (
        isinstance(source_row, bool) or not isinstance(source_row, int) or source_row < 1
    ):
        raise ScheduleError(
            f"{path}: запись {ident!r}: source_row должен быть целым числом или null."
        )
    return Operation(
        id=ident,
        title=title,
        group=group,
        kind=kind,
        interval_months=interval,
        source_row=source_row,
    )


def load_schedule(path: Path) -> tuple[Operation, ...]:
    """Читает регламент; при нарушении схемы бросает `ScheduleError` с путём и id."""
    raw = _read_json(path)
    if not isinstance(raw, list):
        raise ScheduleError(f"{path}: ожидается массив записей регламента.")
    operations: list[Operation] = []
    seen: set[str] = set()
    for item in raw:
        operation = _parse_operation(path, item)
        if operation.id in seen:
            raise ScheduleError(f"{path}: повторяющийся id {operation.id!r}.")
        seen.add(operation.id)
        operations.append(operation)
    return tuple(operations)


def _parse_seed_date(path: Path, ident: str, value: Any) -> date | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ScheduleError(
            f"{path}: запись {ident!r}: дата должна быть строкой YYYY-MM-DD или null."
        )
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ScheduleError(
            f"{path}: запись {ident!r}: некорректная дата {value!r}, ожидается YYYY-MM-DD."
        ) from None


def load_seed(path: Path, known_ids: set[str] | None = None) -> Seed:
    """Читает сид; `known_ids` позволяет поймать опечатку в id записи."""
    raw = _read_json(path)
    if not isinstance(raw, dict):
        raise ScheduleError(f"{path}: ожидается объект с полями operations и mileage.")
    operations_raw = raw.get("operations")
    if not isinstance(operations_raw, dict):
        raise ScheduleError(f"{path}: поле operations должно быть объектом id -> дата.")
    operations: dict[str, date | None] = {}
    for ident, value in operations_raw.items():
        if not isinstance(ident, str) or not ID_PATTERN.fullmatch(ident):
            raise ScheduleError(f"{path}: некорректный id {ident!r}, ожидается snake_case.")
        if known_ids is not None and ident not in known_ids:
            raise ScheduleError(f"{path}: запись {ident!r} отсутствует в регламенте.")
        operations[ident] = _parse_seed_date(path, ident, value)
    mileage = raw.get("mileage")
    if mileage is not None and (
        isinstance(mileage, bool) or not isinstance(mileage, int) or mileage < 0
    ):
        raise ScheduleError(f"{path}: mileage должен быть целым числом >= 0 или null.")
    return Seed(operations=operations, mileage=mileage)
