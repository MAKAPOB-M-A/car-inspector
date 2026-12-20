# Tasks: state-dump-command

- [x] **Снимок состояния в хранилище** — метод `StateStore.snapshot() -> bytes`: сначала `get()` (создаёт файл при отсутствии, валидирует), затем чтение байтов `state.json`; `OSError` → `StorageError`.
  - Files: `src/car_inspector/storage.py`
  - Acceptance: при существующем файле возвращаются его байты без изменений; при отсутствии файл создаётся и возвращается валидный JSON; при `OSError` бросается `StorageError` с текстом без токена.

- [x] **Команда `/dump` и тексты** — обработчик `Command("dump")`: `snapshot()` → `message.answer_document(BufferedInputFile(...))` с подписью-датой; `StorageError` логируется как `event=state_dump_failed`, владельцу уходит `DUMP_ERROR`; константы `DUMP_FILENAME`, `DUMP_CAPTION`, `DUMP_ERROR` и строка `/dump` в `START_TEXT`.
  - Files: `src/car_inspector/bot/handlers.py`, `src/car_inspector/bot/texts.py`
  - Acceptance: `/dump` от владельца присылает документ `state.json` с подписью `ДД.ММ.ГГГГ`; при ошибке чтения приходит `DUMP_ERROR` без пути; `/start` показывает строку `/dump — скачать state.json`; новых зависимостей нет.

- [x] **Verification** — гейты и ручная проверка сценариев.
  - Files: —
  - Acceptance: `ruff check .`, `mypy src`, `ruff format --check .` без ошибок; сценарии `state-dump` воспроизведены офлайн (документ, отсутствие файла, ошибка чтения, чужой чат, справка); отправленное содержимое побайтно совпадает с файлом.
