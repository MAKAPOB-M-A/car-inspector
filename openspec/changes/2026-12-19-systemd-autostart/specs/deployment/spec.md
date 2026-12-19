# Spec: deployment

Установка бота на Ubuntu как системной службы systemd с автозапуском после перезагрузки ВМ.

## Requirements

- `deploy/install.sh` запускается от root на Ubuntu и завершается с ненулевым кодом при любой ошибке.
- Скрипт отказывается работать, если `/etc/os-release` описывает не Ubuntu, и называет обнаруженный `ID`.
- При отсутствии `python3.13` скрипт подключает `ppa:deadsnakes/ppa` и ставит `python3.13`, `python3.13-venv`, `python3.13-dev`; при наличии — не трогает apt-источники.
- Пакеты ставятся с `DEBIAN_FRONTEND=noninteractive` и `-o DPkg::Lock::Timeout=120`.
- Скрипт создаёт системного пользователя `carinspector` (`--system --user-group`, шелл `/usr/sbin/nologin`, домашний каталог `/opt/car-inspector`), если его нет.
- Проект синхронизируется в `/opt/car-inspector` через `rsync -a --delete` с исключениями: `.env`, `data/state.json`, `.venv`, `.git`, `__pycache__`, `*.py[cod]`, `.code-graph`, `.coograph`, `.mypy_cache`, `.ruff_cache`, dev-only каталоги.
- Исключённые файлы переживают любой редеплой; `--delete-excluded` не используется.
- Если `.env` отсутствует, скрипт создаёт его из `.env.example` с правами `600`, владельцем `carinspector`, сообщает, какие переменные заполнить, и завершается с ошибкой.
- `--token <TOKEN>` и `--chat-id <ID>` (в формах с пробелом и через `=`) записывают значения в `.env`, не выводя их в stdout и stderr.
- Некорректный формат токена (`<цифры>:<строка>`) или chat id (целое, возможно отрицательное) — ошибка с кодом 1 и сообщением без самого значения.
- `--help` печатает справку и завершается с кодом 0, не требуя root.
- Существующий `.env` всегда получает владельца `carinspector` и права `600`.
- `.venv` создаётся интерпретатором `python3.13` от имени `carinspector`; венв, созданный другим минорным Python, пересоздаётся.
- Зависимости ставятся командой `pip install -e` без `[dev]`, чтобы `PROJECT_ROOT` указывал на `/opt/car-inspector`.
- Перед установкой юнита выполняется `python -m car_inspector --selfcheck` от имени `carinspector`; при ненулевом коде установка прерывается.
- Перед установкой юнита токен проверяется запросом `getMe` к Telegram от имени `carinspector`; ответ 401/404 прерывает установку, недоступность сети выводит предупреждение и не блокирует её.
- Перед синхронизацией работающая служба останавливается. Если установка прерывается до синхронизации, скрипт запускает службу обратно; если после — оставляет её остановленной и сообщает, что код уже обновлён, а установка не завершена.
- Юнит `/etc/systemd/system/car-inspector.service` содержит: `Type=simple`, `User=carinspector`, `Group=carinspector`, `WorkingDirectory=/opt/car-inspector`, `ExecStart=/opt/car-inspector/.venv/bin/python -m car_inspector`, `Restart=always`, `RestartSec=10`, `StartLimitIntervalSec=60`, `StartLimitBurst=5`, `After=network-online.target`, `Wants=network-online.target`, `NoNewPrivileges=yes`, `PrivateTmp=yes`, `ProtectSystem=strict`, `ProtectHome=yes`, `ReadWritePaths=/opt/car-inspector/data`, `Environment=PYTHONUNBUFFERED=1`, `WantedBy=multi-user.target`.
- После установки скрипт выполняет `daemon-reload`, `enable`, `restart` и проверяет `is-active`; при неудаче печатает `status` и подсказку про `journalctl`, завершаясь с ошибкой.
- Логи процесса уходят в journald; токен не попадает ни в вывод скрипта, ни в юнит.
- Повторный запуск обновляет код и зависимости, сохраняя `.env` и `data/state.json`.
- `.sh` и `.service` хранятся в репозитории с LF.

## Scenarios

### Scenario: первый запуск на чистой ВМ
- Given: Ubuntu без `python3.13`, без пользователя `carinspector`, проект скопирован в `/root/car-inspector`.
- When: `sudo bash deploy/install.sh`, затем заполнен `.env` и скрипт запущен снова.
- Then: Python 3.13 установлен из deadsnakes, пользователь создан, проект в `/opt/car-inspector`, `.venv` собран, `selfcheck` прошёл, служба `active (running)`, `systemctl is-enabled car-inspector` возвращает `enabled`.

### Scenario: установка одной командой
- Given: на ВМ нет `/opt/car-inspector` и `.env`.
- When: `sudo bash deploy/install.sh --token 123456:AAA --chat-id 42`.
- Then: `/opt/car-inspector/.env` содержит оба значения и имеет права `600`; установка доходит до `active`; значения не встречаются ни в выводе скрипта, ни в журнале.

### Scenario: некорректный токен в аргументах
- Given: `--token abc`.
- When: скрипт разбирает аргументы.
- Then: код 1, сообщение говорит об ожидаемом формате и не воспроизводит `abc`.

### Scenario: справка без root
- Given: обычный пользователь.
- When: `bash deploy/install.sh --help`.
- Then: печатается справка, код 0, apt и systemd не вызываются.

### Scenario: отсутствует `.env`
- Given: первый запуск, `.env` в источнике исключён или отсутствует.
- When: скрипт доходит до проверки конфигурации.
- Then: создан `/opt/car-inspector/.env` из `.env.example` с правами `600`, скрипт завершился с ошибкой и назвал `TELEGRAM_BOT_TOKEN` и `OWNER_CHAT_ID`; служба не включена.

### Scenario: редеплой сохраняет состояние
- Given: служба работает, в `data/state.json` есть история, в `.env` — рабочий токен.
- When: проект в источнике изменён и `install.sh` запущен снова.
- Then: код обновлён, удалённые из репозитория файлы исчезли из `/opt`, `data/state.json` и `.env` не изменились, служба перезапущена.

### Scenario: перезагрузка ВМ
- Given: служба включена.
- When: ВМ перезагружена и поднята сеть.
- Then: служба запущена без вмешательства, в журнале `event=started`.

### Scenario: падение polling
- Given: служба работает, сеть пропала.
- When: задача polling завершилась ошибкой и процесс вышел с кодом 0.
- Then: systemd перезапускает службу через `RestartSec`, в журнале повторный `event=started`.

### Scenario: неверный токен
- Given: в `.env` указан нерабочий или отозванный токен.
- When: запущен `install.sh`.
- Then: `getMe` получает 401/404, скрипт завершается с ошибкой до `systemctl enable`, служба не запускается.

### Scenario: Telegram недоступен при установке
- Given: на ВМ нет доступа к `api.telegram.org`.
- When: `install.sh` доходит до проверки токена.
- Then: выводится предупреждение «проверка токена пропущена», установка продолжается, служба включается.

### Scenario: остановка службы при обновлении
- Given: служба работает.
- When: обновление падает до синхронизации (например, на `apt-get`).
- Then: служба запущена обратно на прежней версии кода.

### Scenario: обновление падает после синхронизации
- Given: служба работает, код уже скопирован в `/opt`.
- When: `pip install` завершается ошибкой.
- Then: служба остаётся остановленной, сообщение называет шаг «установка зависимостей» и просит повторить запуск; новая версия кода не стартует автоматически.

### Scenario: восстановление после лимита рестартов
- Given: юнит ранее упал пять раз и systemd помечает его `failed`.
- When: `.env` исправлен и `install.sh` запущен снова.
- Then: `systemctl reset-failed` снимает блокировку, служба запускается.

### Scenario: не-Ubuntu
- Given: ВМ с `ID=debian`.
- When: `bash deploy/install.sh`.
- Then: скрипт завершается с ошибкой «поддерживается только Ubuntu» и ничего не меняет.
