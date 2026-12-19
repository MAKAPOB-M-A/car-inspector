# Tasks: systemd-autostart

- [x] **Юнит systemd** — описание службы с автозапуском, рестартом и ограничением прав.
  - Files: `deploy/car-inspector.service`
  - Acceptance: `Restart=always`, `RestartSec=10`, `StartLimitBurst=5`, `User/Group=carinspector`, `WorkingDirectory=/opt/car-inspector`, `ExecStart` на `.venv/bin/python -m car_inspector`, `ReadWritePaths=/opt/car-inspector/data`, `WantedBy=multi-user.target`.

- [x] **Установка Python 3.13 и учётки** — проверки ОС и root, deadsnakes только при отсутствии интерпретатора, системный пользователь `carinspector`.
  - Files: `deploy/install.sh`
  - Acceptance: на Ubuntu без `python3.13` ставит `python3.13`/`venv`/`dev` из PPA; при наличии PPA не подключает; `ID=debian` даёт ошибку; повторный запуск не пересоздаёт существующего пользователя.

- [x] **Синхронизация и зависимости** — rsync с исключениями, `.env` из примера, венв и `pip install -e`.
  - Files: `deploy/install.sh`
  - Acceptance: `.env` и `data/state.json` на приёмнике не меняются при редеплое; отсутствующий `.env` создаётся с `600` и останавливает установку; `.venv` создаётся `python3.13` от `carinspector`; пакет ставится без `[dev]`.

- [x] **Служба и восстановление при ошибке** — `selfcheck`, проверка токена, установка юнита, `enable`/`restart`, проверка `is-active`, возврат службы только до синхронизации.
  - Files: `deploy/install.sh`
  - Acceptance: отозванный токен прерывает установку до `enable`; недоступность Telegram даёт предупреждение; успешная установка заканчивается `active` и подсказкой `journalctl`; падение до синхронизации возвращает службу, после — оставляет остановленной с сообщением о шаге.

- [x] **Документация и переносы строк** — раздел README про автозапуск и обновление, запись в GOTCHAS, `.gitattributes`.
  - Files: `README.md`, `GOTCHAS.md`, `.gitattributes`
  - Acceptance: README описывает `sudo bash deploy/install.sh`, заполнение `.env`, обновление и команды `systemctl`/`journalctl`; убрано утверждение «Автозапуск не настроен»; `GOTCHAS.md` содержит симптом/cause/fix для editable-установки; `.sh` и `.service` объявлены с `eol=lf`.

- [x] **Verification** — синтаксис, гейты, отсутствие CRLF.
  - Files: —
  - Acceptance: `bash -n deploy/install.sh` без ошибок; в `deploy/**` нет CRLF и BOM; `ruff check .`, `ruff format --check .`, `mypy src` без ошибок; в `deploy/**` нет токена.

## Review Fixes

- [x] **Служба не стартует непроверенный код** — флаг `CODE_SYNCED`: после успешной синхронизации падение установки оставляет службу остановленной с сообщением, до синхронизации — возвращает её в работу (`deploy/install.sh`).
- [x] **Проверка токена** — `getMe` перед установкой юнита; 401/404 прерывают установку, недоступность сети даёт предупреждение (`deploy/install.sh`).
- [x] **Восстановление после `StartLimitBurst`** — `systemctl reset-failed` перед `enable`, чтобы повторный запуск установщика поднимал службу после пяти неудачных стартов (`deploy/install.sh`).
- [x] **Имя шага в ошибке** — `log()` запоминает текущий шаг, trap печатает его при сбое (`deploy/install.sh`).
- [x] **Точность README** — токен хранится в `/opt/car-inspector/.env` с правами `600`; скрипт копирует проект, а не переносит (`README.md`).

## Follow-up: параметры установки

- [x] **`--token` и `--chat-id`** — разбор аргументов (с пробелом и через `=`), запись значений в `.env` через awk без вывода, создание `.env` из примера при отсутствии, проверка заполненности, `--help` без root (`deploy/install.sh`).
- [x] **Валидация форматов** — токен `^[0-9]+:[A-Za-z0-9_-]+$`, chat id `^-?[0-9]+$`; сообщение об ошибке не воспроизводит значение (`deploy/install.sh`).
- [x] **Документация** — README и `--help` описывают флаги и предупреждают о токене в истории shell и `ps` (`README.md`, `deploy/install.sh`).
