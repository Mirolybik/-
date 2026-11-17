#!/usr/bin/env bash
#
# Запуск dev-сервера VeloTrack.
#
# Использование:
#   ./run.sh              # порт по умолчанию (8001)
#   ./run.sh 8080         # явный порт
#   PORT=8080 ./run.sh    # порт через переменную окружения
#   ./run.sh 8001 0.0.0.0 # порт и адрес прослушивания
#
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

PORT="${1:-${PORT:-8001}}"
HOST="${2:-127.0.0.1}"
VENV_DIR="$PROJECT_DIR/.venv"
PYTHON="$VENV_DIR/bin/python"

if [[ ! -x "$PYTHON" ]]; then
    echo "Ошибка: не найден интерпретатор $PYTHON" >&2
    echo "Создайте окружение и установите зависимости:" >&2
    echo "  python3 -m venv .venv" >&2
    echo "  .venv/bin/pip install -r requirements.txt" >&2
    exit 1
fi

if ! "$PYTHON" -c "import django" 2>/dev/null; then
    echo "Ошибка: Django не установлен в $VENV_DIR" >&2
    echo "Установите зависимости: .venv/bin/pip install -r requirements.txt" >&2
    exit 1
fi

if command -v ss >/dev/null 2>&1 && ss -ltn 2>/dev/null | grep -qE ":${PORT}\b"; then
    echo "Ошибка: порт ${PORT} уже занят." >&2
    echo "Укажите другой порт, например: ./run.sh 8002" >&2
    exit 1
fi

echo "Применение миграций..."
"$PYTHON" manage.py migrate --noinput

echo "Запуск VeloTrack на http://${HOST}:${PORT}/"
echo "Остановка — Ctrl+C"
echo

exec "$PYTHON" manage.py runserver "${HOST}:${PORT}"
