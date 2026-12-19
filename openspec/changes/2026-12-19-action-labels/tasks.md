# Tasks: action-labels

- [ ] **Метки действий в текстах** — константы `ACTION_INSPECT`/`ACTION_REPLACE`, функция `action_label(operation)`, метка в напоминании и во всех строках `/status` (со сроком, без даты, справочные).
  - Files: `src/car_inspector/bot/texts.py`
  - Acceptance: напоминание по `engine_oil` содержит `Действие: Заменить`, по `tires` — `Действие: Проверить`; `/status` для записи с датой начинается с `• Проверить:`/`• Заменить:`; записи без даты и справочные тоже с меткой; шаблоны остаются русскими константами.

- [ ] **Метка в `--selfcheck`** — все три варианта вывода (срок, без даты, справочно) используют `texts.action_label`.
  - Files: `src/car_inspector/__main__.py`
  - Acceptance: `--selfcheck --today 2027-06-01` печатает `brake_pedal: Проверить — …`, `engine_oil: Заменить — …`, `coolant: Проверить — … — справочно, без напоминаний`; `id` и порядок строк не меняются.

- [ ] **Verification** — гейты и ручная проверка формата.
  - Files: —
  - Acceptance: `ruff check .`, `mypy src`, `ruff format --check .` без ошибок; рендер напоминания и `/status` проверен для `inspect`, `replace`, записи без даты и справочной; живой запуск с удалённым `state.json` показывает метки в реальных сообщениях.
