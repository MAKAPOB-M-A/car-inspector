---
description: Conventions for pytest test files — loaded only when editing tests.
applyTo: "**/test_*.py"
---

# Testing Conventions

## Framework

- pytest + pytest-asyncio; асинхронные тесты помечать `@pytest.mark.asyncio` (или `asyncio_mode = auto`).
- Общие фикстуры — в `tests/conftest.py`; фикстуры с областью видимости по умолчанию — function.

## File Placement

- Тесты — в `tests/`, структура повторяет `src/`.
- Файлы `test_<module>.py`; тесты интеграции с MAX — в `tests/integration/`.

## Naming

- Имя теста описывает поведение: `test_retries_on_429`, а не `test_client_method`.
- Одна проверяемая мысль на тест; связанные случаи группировать классом.

## Setup / Teardown

- `pytest.fixture` вместо общего изменяемого состояния между тестами.
- Временные файлы — `tmp_path`; окружение (`TELEGRAM_BOT_TOKEN` и др.) — через `monkeypatch.setenv`.

## Assertions

- Явные `assert` вместо сравнения снимков для логики.
- Проверять граничные случаи: `None`, пустые коллекции, таймауты, 429/5xx, некорректный JSON.

## Mocking

- Мокать на границе: HTTP к Telegram Bot API (моки aiogram-сессии или `respx`), время, переменные окружения.
- Проверять обработчики aiogram через поддельные `Update`/`Message`-объекты, не через реальную сеть.
- Не мокать внутренние функции проекта без необходимости — тестировать через публичный интерфейс.
- В `afterEach`-эквиваленте (`yield`-фикстура) сбрасывать моки и переменные окружения.
