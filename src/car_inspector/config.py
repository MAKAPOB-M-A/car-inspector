"""Конфигурация приложения из переменных окружения."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from dotenv import load_dotenv

LOGGER = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TZ = "Europe/Moscow"
DEFAULT_REMINDER_HOUR = 14

TOKEN_ENV = "TELEGRAM_BOT_TOKEN"
OWNER_ENV = "OWNER_CHAT_ID"
TZ_ENV = "TZ"
HOUR_ENV = "REMINDER_HOUR"


class ConfigError(Exception):
    """Конфигурация неполная или некорректная; текст безопасен для показа."""


@dataclass(frozen=True)
class Config:
    telegram_bot_token: str
    owner_chat_id: int
    timezone: ZoneInfo
    reminder_hour: int
    data_dir: Path
    schedule_path: Path
    seed_path: Path
    state_path: Path


def _required(env: dict[str, str], name: str, hint: str) -> str:
    value = env.get(name, "").strip()
    if not value:
        raise ConfigError(f"{name} не задан. {hint}")
    return value


def _parse_owner(env: dict[str, str]) -> int:
    raw = _required(env, OWNER_ENV, "Укажите chat_id владельца в .env.")
    try:
        return int(raw)
    except ValueError:
        raise ConfigError(f"{OWNER_ENV} должен быть целым числом.") from None


def _parse_hour(env: dict[str, str]) -> int:
    raw = env.get(HOUR_ENV, "").strip()
    if not raw:
        return DEFAULT_REMINDER_HOUR
    try:
        hour = int(raw)
    except ValueError:
        raise ConfigError(f"{HOUR_ENV} должен быть целым числом от 0 до 23.") from None
    if not 0 <= hour <= 23:
        raise ConfigError(f"{HOUR_ENV} должен быть целым числом от 0 до 23.")
    return hour


def _parse_timezone(env: dict[str, str]) -> ZoneInfo:
    name = env.get(TZ_ENV, "").strip() or DEFAULT_TZ
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError:
        raise ConfigError(f"Часовой пояс {name!r} не найден в системе.") from None


def load_config() -> Config:
    """Собирает конфигурацию из окружения и `.env`; бросает `ConfigError`."""
    load_dotenv(PROJECT_ROOT / ".env")
    env = dict(os.environ)
    data_dir = PROJECT_ROOT / "data"
    config = Config(
        telegram_bot_token=_required(
            env,
            TOKEN_ENV,
            "Укажите токен бота в .env или переменной окружения.",
        ),
        owner_chat_id=_parse_owner(env),
        timezone=_parse_timezone(env),
        reminder_hour=_parse_hour(env),
        data_dir=data_dir,
        schedule_path=data_dir / "schedule.json",
        seed_path=data_dir / "seed.json",
        state_path=data_dir / "state.json",
    )
    LOGGER.debug(
        "event=config_loaded tz=%s reminder_hour=%d", config.timezone.key, config.reminder_hour
    )
    return config
