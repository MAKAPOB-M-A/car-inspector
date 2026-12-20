"""Состояние в `data/state.json`: создание из сида, атомарная запись, reseed."""

from __future__ import annotations

import asyncio
import json
import os
import tempfile
from collections.abc import Callable, Sequence
from datetime import date, datetime
from pathlib import Path
from typing import Any

from car_inspector.models import Operation, OperationState, Seed, State

STATE_VERSION = 1


class StorageError(Exception):
    """Состояние не читается или повреждено; текст безопасен для показа."""


def create_state(schedule: Sequence[Operation], seed: Seed) -> State:
    operations = {
        operation.id: OperationState(
            last_done=seed.operations.get(operation.id),
            last_notified=None,
        )
        for operation in schedule
    }
    return State(
        version=STATE_VERSION,
        mileage=seed.mileage,
        inspection_reminders=True,
        last_heartbeat_at=None,
        operations=operations,
    )


def _state_to_json(state: State) -> dict[str, Any]:
    heartbeat = state.last_heartbeat_at
    return {
        "version": state.version,
        "mileage": state.mileage,
        "inspection_reminders": state.inspection_reminders,
        "last_heartbeat_at": heartbeat.isoformat(timespec="seconds") if heartbeat else None,
        "operations": {
            operation_id: {
                "last_done": operation.last_done.isoformat() if operation.last_done else None,
                "last_notified": (
                    operation.last_notified.isoformat() if operation.last_notified else None
                ),
            }
            for operation_id, operation in state.operations.items()
        },
    }


def save_state(path: Path, state: State) -> None:
    """Пишет состояние во временный файл рядом и подменяет им `state.json`."""
    payload = json.dumps(_state_to_json(state), ensure_ascii=False, indent=2) + "\n"
    temp_path: Path | None = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f"{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temp_path = Path(handle.name)
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_path, path)
    except OSError as exc:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
        raise StorageError(f"{path}: не удалось записать состояние ({exc.strerror}).") from None


def _corrupt(path: Path, detail: str) -> StorageError:
    return StorageError(
        f"{path}: повреждённое состояние — {detail}. Исправьте файл или запустите с --reseed."
    )


def _parse_date(state_path: Path, operation_id: str, field: str, value: Any) -> date | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise _corrupt(state_path, f"запись {operation_id!r}: поле {field} должно быть датой")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise _corrupt(
            state_path, f"запись {operation_id!r}: некорректная дата {value!r} в {field}"
        ) from None


def _parse_heartbeat(state_path: Path, value: Any) -> datetime | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise _corrupt(state_path, "поле last_heartbeat_at должно быть датой или null")
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        raise _corrupt(state_path, f"некорректная дата в last_heartbeat_at: {value!r}") from None
    if moment.tzinfo is None:
        raise _corrupt(state_path, "last_heartbeat_at должен содержать часовой пояс")
    return moment


def _parse_state(path: Path, raw: Any) -> State:
    if not isinstance(raw, dict):
        raise _corrupt(path, "ожидается объект")
    required = ("version", "mileage", "inspection_reminders", "last_heartbeat_at", "operations")
    for key in required:
        if key not in raw:
            raise _corrupt(path, f"отсутствует поле {key}")
    if raw["version"] != STATE_VERSION:
        raise _corrupt(path, f"неизвестная версия {raw['version']!r}")
    mileage = raw["mileage"]
    if mileage is not None and (
        isinstance(mileage, bool) or not isinstance(mileage, int) or mileage < 0
    ):
        raise _corrupt(path, "mileage должен быть целым числом >= 0 или null")
    flag = raw["inspection_reminders"]
    if not isinstance(flag, bool):
        raise _corrupt(path, "inspection_reminders должен быть true или false")
    operations_raw = raw["operations"]
    if not isinstance(operations_raw, dict):
        raise _corrupt(path, "operations должен быть объектом")
    operations: dict[str, OperationState] = {}
    for operation_id, value in operations_raw.items():
        if not isinstance(value, dict):
            raise _corrupt(path, f"запись {operation_id!r} должна быть объектом")
        if "last_done" not in value or "last_notified" not in value:
            raise _corrupt(path, f"запись {operation_id!r}: нет last_done или last_notified")
        operations[operation_id] = OperationState(
            last_done=_parse_date(path, operation_id, "last_done", value["last_done"]),
            last_notified=_parse_date(path, operation_id, "last_notified", value["last_notified"]),
        )
    return State(
        version=STATE_VERSION,
        mileage=mileage,
        inspection_reminders=flag,
        last_heartbeat_at=_parse_heartbeat(path, raw["last_heartbeat_at"]),
        operations=operations,
    )


def load_state(path: Path) -> State:
    """Читает состояние; повреждённый файл не перезаписывает, а бросает `StorageError`."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise StorageError(
            f"{path}: файл не читается ({exc.strerror}). Проверьте путь или запустите с --reseed."
        ) from None
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise _corrupt(path, f"некорректный JSON — {exc.msg} (строка {exc.lineno})") from None
    return _parse_state(path, raw)


def load_or_init(path: Path, schedule: Sequence[Operation], seed: Seed) -> State:
    """Первый запуск создаёт состояние из сида; существующее не трогает."""
    if not path.exists():
        state = create_state(schedule, seed)
        save_state(path, state)
        return state
    return load_state(path)


def reseed(path: Path, schedule: Sequence[Operation], seed: Seed) -> State:
    """Пересоздаёт состояние из сида, затирая текущие даты."""
    state = create_state(schedule, seed)
    save_state(path, state)
    return state


class StateStore:
    """Серийный доступ к `state.json` из обработчиков бота и планировщика."""

    def __init__(self, path: Path, schedule: Sequence[Operation], seed: Seed) -> None:
        self._path = path
        self._schedule = schedule
        self._seed = seed
        self._lock = asyncio.Lock()

    def get(self) -> State:
        return load_or_init(self._path, self._schedule, self._seed)

    def snapshot(self) -> bytes:
        """Возвращает текущие байты `state.json`, создавая файл при отсутствии."""
        self.get()
        try:
            return self._path.read_bytes()
        except OSError as exc:
            raise StorageError(
                f"{self._path}: не удалось прочитать состояние ({exc.strerror})."
            ) from None

    async def update(self, mutate: Callable[[State], State]) -> State:
        async with self._lock:
            state = load_or_init(self._path, self._schedule, self._seed)
            updated = mutate(state)
            if updated != state:
                save_state(self._path, updated)
            return updated
