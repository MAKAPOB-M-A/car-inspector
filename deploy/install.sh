#!/usr/bin/env bash
# Установка и обновление car-inspector на Ubuntu: Python 3.13, зависимости
# и системная служба systemd с автозапуском после перезагрузки ВМ.
# Запуск: sudo bash deploy/install.sh
set -euo pipefail
umask 022

SERVICE_NAME="car-inspector"
SERVICE_USER="carinspector"
INSTALL_DIR="/opt/car-inspector"
UNIT_PATH="/etc/systemd/system/${SERVICE_NAME}.service"
PYTHON_BIN="python3.13"
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

SERVICE_WAS_RUNNING=0
CODE_SYNCED=0
STEP="подготовка"

log() {
  STEP="$*"
  printf '==> %s\n' "$*"
}

fail() {
  printf 'ошибка: %s\n' "$*" >&2
  exit 1
}

usage() {
  cat <<'EOF'
Установка и обновление car-inspector на Ubuntu.

Использование:
  sudo bash deploy/install.sh [--token <TOKEN>] [--chat-id <ID>]

  --token <TOKEN>   TELEGRAM_BOT_TOKEN от @BotFather
  --chat-id <ID>    OWNER_CHAT_ID владельца
  -h, --help        эта справка

Значения записываются в /opt/car-inspector/.env с правами 600 и не выводятся
на экран. Без флагов скрипт создаёт .env из .env.example и останавливается.
Токен, переданный аргументом, остаётся в истории shell и виден в ps, пока идёт
установка: после установки удалите строку из истории.
EOF
}

TOKEN_ARG=""
CHAT_ID_ARG=""

while [ "$#" -gt 0 ]; do
  case "$1" in
    -h|--help)
      usage
      exit 0
      ;;
    --token=*)
      TOKEN_ARG="${1#--token=}"
      shift
      ;;
    --token)
      [ "$#" -ge 2 ] || fail "--token требует значение"
      TOKEN_ARG="$2"
      shift 2
      ;;
    --chat-id=*)
      CHAT_ID_ARG="${1#--chat-id=}"
      shift
      ;;
    --chat-id|--owner-chat-id)
      [ "$#" -ge 2 ] || fail "$1 требует значение"
      CHAT_ID_ARG="$2"
      shift 2
      ;;
    *)
      fail "неизвестный аргумент: $1 (см. --help)"
      ;;
  esac
done

if [ -n "$TOKEN_ARG" ] && ! [[ "$TOKEN_ARG" =~ ^[0-9]+:[A-Za-z0-9_-]+$ ]]; then
  fail "значение --token не похоже на токен BotFather (ожидается <цифры>:<строка>)"
fi
if [ -n "$CHAT_ID_ARG" ] && ! [[ "$CHAT_ID_ARG" =~ ^-?[0-9]+$ ]]; then
  fail "значение --chat-id должно быть целым числом"
fi

on_exit() {
  local code=$?
  if [ "$code" -ne 0 ]; then
    printf 'ошибка: установка прервана на шаге «%s» (код %d).\n' "$STEP" "$code" >&2
    if [ "$SERVICE_WAS_RUNNING" -eq 1 ] && [ "$CODE_SYNCED" -eq 0 ]; then
      printf 'служба %s была остановлена, возвращаю её в работу.\n' "$SERVICE_NAME" >&2
      systemctl start "$SERVICE_NAME" || true
    elif [ "$SERVICE_WAS_RUNNING" -eq 1 ]; then
      printf 'служба %s оставлена остановленной: код в %s уже обновлён, но установка не завершена.\n' \
        "$SERVICE_NAME" "$INSTALL_DIR" >&2
      printf 'исправьте ошибку и запустите скрипт снова.\n' >&2
    fi
  fi
}

apt_update() { apt-get update -o DPkg::Lock::Timeout=120; }
apt_install() { apt-get install -y -o DPkg::Lock::Timeout=120 "$@"; }

set_env_value() {
  local key="$1" value="$2" file="$3" tmp="${3}.new"
  awk -v key="$key" -v value="$value" '
    BEGIN { found = 0 }
    index($0, key "=") == 1 { print key "=" value; found = 1; next }
    { print }
    END { if (!found) print key "=" value }
  ' "$file" > "$tmp"
  mv "$tmp" "$file"
}

check_telegram_token() {
  runuser -u "$SERVICE_USER" -- env HOME="$INSTALL_DIR" \
    "$VENV_PYTHON" - "$INSTALL_DIR/.env" <<'PY'
import sys
import urllib.error
import urllib.request

from dotenv import dotenv_values

token = (dotenv_values(sys.argv[1]).get("TELEGRAM_BOT_TOKEN") or "").strip()
if not token:
    print("TELEGRAM_BOT_TOKEN не задан в .env")
    raise SystemExit(1)

request = urllib.request.Request(f"https://api.telegram.org/bot{token}/getMe")
try:
    with urllib.request.urlopen(request, timeout=10) as response:
        response.read()
except urllib.error.HTTPError as exc:
    if exc.code in (401, 404):
        print("Telegram отклонил токен (HTTP %d)" % exc.code)
        raise SystemExit(1) from None
    print("проверка токена пропущена: HTTP %d" % exc.code)
    raise SystemExit(0) from None
except (urllib.error.URLError, TimeoutError, OSError):
    print("проверка токена пропущена: Telegram недоступен")
    raise SystemExit(0) from None
PY
}

[ "$(id -u)" -eq 0 ] || fail "запускайте от root: sudo bash $0"
[ -r /etc/os-release ] || fail "/etc/os-release не найден: это не Ubuntu."
# shellcheck disable=SC1091
. /etc/os-release
[ "${ID:-}" = "ubuntu" ] || fail "поддерживается только Ubuntu (обнаружено ID=${ID:-неизвестно})."
[ -f "$PROJECT_DIR/.env.example" ] || fail "$PROJECT_DIR/.env.example не найден: запускайте скрипт из каталога проекта."
[ -f "$PROJECT_DIR/deploy/${SERVICE_NAME}.service" ] \
  || fail "не найден deploy/${SERVICE_NAME}.service рядом со скриптом."

trap on_exit EXIT

export DEBIAN_FRONTEND=noninteractive

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  log "Python 3.13 не найден: подключаю deadsnakes"
  apt_update
  apt_install software-properties-common ca-certificates
  add-apt-repository -y ppa:deadsnakes/ppa
  apt_update
  apt_install python3.13 python3.13-venv python3.13-dev
fi

if ! "$PYTHON_BIN" -c 'import ensurepip, venv' >/dev/null 2>&1; then
  log "дополняю Python 3.13 пакетами venv и ensurepip"
  apt_install python3.13-venv python3.13-dev
fi
"$PYTHON_BIN" -c 'import ensurepip, venv' >/dev/null 2>&1 \
  || fail "$PYTHON_BIN не умеет создавать виртуальные окружения; поставьте python3.13-venv."

if ! command -v rsync >/dev/null 2>&1; then
  log "устанавливаю rsync"
  apt_install rsync
fi

if ! id -u "$SERVICE_USER" >/dev/null 2>&1; then
  log "создаю системного пользователя $SERVICE_USER"
  useradd --system --user-group --home-dir "$INSTALL_DIR" \
    --shell /usr/sbin/nologin "$SERVICE_USER"
fi
SERVICE_GROUP="$(id -gn "$SERVICE_USER")"
[ "$SERVICE_GROUP" = "$SERVICE_USER" ] \
  || fail "основная группа $SERVICE_USER — $SERVICE_GROUP, а юнит ожидает $SERVICE_USER."

if systemctl is-active --quiet "$SERVICE_NAME"; then
  log "останавливаю работающую службу $SERVICE_NAME"
  SERVICE_WAS_RUNNING=1
  systemctl stop "$SERVICE_NAME"
fi

if [ "$(readlink -f "$PROJECT_DIR")" = "$(readlink -f "$INSTALL_DIR")" ]; then
  log "проект уже лежит в $INSTALL_DIR: синхронизация не нужна"
else
  log "синхронизирую проект в $INSTALL_DIR"
  mkdir -p "$INSTALL_DIR"
  # --delete-excluded не используется: он снял бы защиту .env и data/state.json.
  rsync -a --delete \
    --exclude='/.env' \
    --exclude='/data/state.json' \
    --exclude='/.venv/' \
    --exclude='/.git/' \
    --exclude='/.github/' \
    --exclude='/.claude/' \
    --exclude='/.code-graph/' \
    --exclude='/.coograph/' \
    --exclude='/.mypy_cache/' \
    --exclude='/.ruff_cache/' \
    --exclude='__pycache__/' \
    --exclude='*.py[cod]' \
    --exclude='/openspec/' \
    --exclude='/docs/' \
    "$PROJECT_DIR/" "$INSTALL_DIR/"
  CODE_SYNCED=1
fi

chown -R "$SERVICE_USER:$SERVICE_GROUP" "$INSTALL_DIR"
mkdir -p "$INSTALL_DIR/data"
chown "$SERVICE_USER:$SERVICE_GROUP" "$INSTALL_DIR/data"

ENV_FILE="$INSTALL_DIR/.env"
ENV_CREATED=0
if [ ! -f "$ENV_FILE" ]; then
  cp "$INSTALL_DIR/.env.example" "$ENV_FILE"
  ENV_CREATED=1
fi
if [ -n "$TOKEN_ARG" ]; then
  set_env_value "TELEGRAM_BOT_TOKEN" "$TOKEN_ARG" "$ENV_FILE"
fi
if [ -n "$CHAT_ID_ARG" ]; then
  set_env_value "OWNER_CHAT_ID" "$CHAT_ID_ARG" "$ENV_FILE"
fi
chown "$SERVICE_USER:$SERVICE_GROUP" "$ENV_FILE"
chmod 600 "$ENV_FILE"

missing_values=()
grep -Eq '^TELEGRAM_BOT_TOKEN=[^[:space:]]+' "$ENV_FILE" || missing_values+=("TELEGRAM_BOT_TOKEN")
grep -Eq '^OWNER_CHAT_ID=[^[:space:]]+' "$ENV_FILE" || missing_values+=("OWNER_CHAT_ID")
if [ "${#missing_values[@]}" -gt 0 ]; then
  created_hint=""
  [ "$ENV_CREATED" -eq 1 ] && created_hint="создан $ENV_FILE из .env.example; "
  fail "${created_hint}не заполнено: ${missing_values[*]}. Передайте --token и --chat-id или отредактируйте файл и запустите скрипт снова."
fi

VENV_PYTHON="$INSTALL_DIR/.venv/bin/python"
if [ -x "$VENV_PYTHON" ]; then
  venv_version="$("$VENV_PYTHON" -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null || echo unknown)"
  if [ "$venv_version" != "3.13" ]; then
    log "существующий .venv ($venv_version) не на Python 3.13: пересоздаю"
    rm -rf "$INSTALL_DIR/.venv"
  fi
fi
if [ ! -x "$VENV_PYTHON" ]; then
  log "создаю .venv"
  runuser -u "$SERVICE_USER" -- env HOME="$INSTALL_DIR" \
    "$PYTHON_BIN" -m venv "$INSTALL_DIR/.venv"
fi

log "ставлю зависимости (editable, без dev)"
runuser -u "$SERVICE_USER" -- env HOME="$INSTALL_DIR" \
  "$VENV_PYTHON" -m pip install --no-cache-dir -e "$INSTALL_DIR"

log "проверяю конфигурацию"
runuser -u "$SERVICE_USER" -- env HOME="$INSTALL_DIR" \
  "$VENV_PYTHON" -m car_inspector --selfcheck \
  || fail "проверка конфигурации не прошла: исправьте $INSTALL_DIR/.env и запустите скрипт снова."

log "проверяю токен бота в Telegram"
check_telegram_token \
  || fail "Telegram отклонил TELEGRAM_BOT_TOKEN: проверьте токен в $INSTALL_DIR/.env."

log "устанавливаю службу $SERVICE_NAME"
install -m 644 "$INSTALL_DIR/deploy/${SERVICE_NAME}.service" "$UNIT_PATH"
systemctl daemon-reload
systemctl reset-failed "$SERVICE_NAME" || true
systemctl enable "$SERVICE_NAME"
systemctl restart "$SERVICE_NAME"
SERVICE_WAS_RUNNING=0

sleep 3
if ! systemctl is-active --quiet "$SERVICE_NAME"; then
  systemctl status "$SERVICE_NAME" --no-pager || true
  fail "служба не запустилась; журнал: journalctl -u $SERVICE_NAME -n 50 --no-pager"
fi

log "готово: $SERVICE_NAME запущена и включена в автозапуск"
printf 'статус:  systemctl status %s\nжурнал:  journalctl -u %s -f\n' \
  "$SERVICE_NAME" "$SERVICE_NAME"
