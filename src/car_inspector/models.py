"""Доменные модели регламента и начальных данных."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, datetime
from typing import Literal

OperationKind = Literal["inspect", "replace"]
Group = Literal["engine", "ignition", "fuel", "chassis"]


@dataclass(frozen=True)
class Operation:
    id: str
    title: str
    group: Group
    kind: OperationKind
    interval_months: int | None
    source_row: int | None

    @property
    def is_reference(self) -> bool:
        """Справочная запись без интервала: напоминаний не даёт."""
        return self.interval_months is None


@dataclass(frozen=True)
class Seed:
    operations: dict[str, date | None]
    mileage: int | None


@dataclass(frozen=True)
class OperationState:
    last_done: date | None = None
    last_notified: date | None = None


@dataclass(frozen=True)
class State:
    version: int
    mileage: int | None
    inspection_reminders: bool
    last_heartbeat_at: datetime | None
    operations: dict[str, OperationState]

    def with_operation(self, operation_id: str, operation: OperationState) -> State:
        operations = dict(self.operations)
        operations[operation_id] = operation
        return replace(self, operations=operations)

    def with_flag(self, enabled: bool) -> State:
        return replace(self, inspection_reminders=enabled)

    def with_mileage(self, mileage: int) -> State:
        return replace(self, mileage=mileage)

    def with_heartbeat(self, moment: datetime) -> State:
        return replace(self, last_heartbeat_at=moment)
