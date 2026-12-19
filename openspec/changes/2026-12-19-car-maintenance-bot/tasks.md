# Tasks: car-maintenance-bot

- [x] **Скелет и конфигурация** — рабочий пакет, установка через pip, конфиг из `.env`, логирование и корректное завершение.
  - Files: `pyproject.toml`, `.env.example`, `.gitignore`, `src/car_inspector/__init__.py`, `src/car_inspector/config.py`, `src/car_inspector/__main__.py`
  - Acceptance: `pip install -e ".[dev]"` проходит; `python -m car_inspector` без `TELEGRAM_BOT_TOKEN` завершается с понятной ошибкой, не печатая значение; `.env` и `data/state.json` в `.gitignore`; SIGTERM завершает процесс с кодом 0.

- [x] **Регламент и сид** — `data/schedule.json` из `docs/docs.md` (28 записей с интервалом + 5 справочных, смешанные операции разделены) и заполняемый `data/seed.json`.
  - Files: `data/schedule.json`, `data/seed.json`, `data/seed.md`, `src/car_inspector/schedule.py`, `src/car_inspector/models.py`
  - Acceptance: 22 `inspect` + 6 `replace` с интервалом и 5 записей с `interval_months: null`; `air_filter_*`, `brake_fluid_*`, `diff_oil_*` присутствуют парами; при битом JSON старт падает с указанием файла и записи; пустой сид даёт «дата не задана» для всех операций.

- [x] **Расчёт сроков** — прижатие месяцев, `due_date`, `lead_date` (10% без потолка), недельный повтор, фильтрация по `inspection_reminders`.
  - Files: `src/car_inspector/reminders.py`
  - Acceptance: `2026-01-31 + 1 мес.` = `2026-02-28`; lead для 6/12/24/96 месяцев = 18/37/73/292 дня; повтор не чаще 7 дней; при `inspection_reminders = false` функция не возвращает `inspect`-операции; все функции принимают дату параметром.

- [x] **Хранилище состояния** — `state.json`, создание из сида, атомарная запись, `--reseed`, `--selfcheck`.
  - Files: `src/car_inspector/storage.py`
  - Acceptance: первый запуск создаёт файл со всеми `id`; повторный запуск не перезаписывает даты; повреждённый JSON останавливает старт с путём и подсказкой `--reseed`; `--reseed` пересоздаёт файл; `--selfcheck` печатает сроки по всем операциям.

- [x] **Бот: команды, кнопки, доступ** — `/start`, `/status`, `/probeg`, `/checks on|off`, `/check`, кнопка «Сделал», owner-guard.
  - Files: `src/car_inspector/bot/__init__.py`, `src/car_inspector/bot/handlers.py`, `src/car_inspector/bot/keyboards.py`, `src/car_inspector/bot/texts.py`, `src/car_inspector/bot/middleware.py`
  - Acceptance: чужой chat_id получает отказ и не меняет `state.json`; `/status` показывает все 28 + 5 записей с остатком дней; «Сделал» сдвигает только свою операцию и идемпотентен в течение дня; `/checks off` сохраняется в файле; все строки — русские константы.

- [x] **Планировщик, heartbeat, догон** — ежедневный прогон в 14:00 МСК, недельный health-пинг, догон после простоя, обработка 429/5xx.
  - Files: `src/car_inspector/scheduler.py`, `src/car_inspector/__main__.py`
  - Acceptance: догон при старте отправляет пропущенное один раз; рестарт через 5 минут после отправки не даёт дубля; heartbeat уходит после 7 дней и содержит дату простоя; 429 ждёт `retry_after`; ошибка одной операции не останавливает прогон; в логах нет токена.

- [x] **Документация и команды проекта** — README с порядком «заполнить сид → `.env` → запуск», обновление команд в `AGENTS.md` под pip и без pytest.
  - Files: `README.md`, `AGENTS.md`
  - Acceptance: в `AGENTS.md` нет `uv run` и pytest в обязательных гейтах; README позволяет поднять бота с нуля по шагам; `.env.example` содержит все переменные без значений.

- [ ] **Verification** — ручной прогон сценариев из всех spec, гейты, живой запуск.
  - Files: —
  - Acceptance: `ruff check .` и `mypy .` без ошибок; все сценарии `schedule`, `reminders`, `state`, `telegram-bot`, `scheduler` воспроизведены вручную через сид и `/status`; живой бот отвечает владельцу, присылает напоминание, «Сделал» сдвигает срок; результат прогона зафиксирован в ответе с логом и датами.

## Review Fixes

- [x] **Heartbeat по фактическому времени** — `elapsed < 7 дней` пропускает отправку; пометка простоя — при `elapsed > 7 дней + 12 ч` (`src/car_inspector/scheduler.py`).
- [x] **Падение polling наблюдаемо** — done-callback логирует `event=polling_failed` и инициирует остановку (`src/car_inspector/__main__.py`).
- [x] **Стек синхронизирован** — `.github/copilot-instructions.md`: pip вместо uv, тесты исключены, `src/` описан как Telegram-бот.
