#!/usr/bin/env bash
# Подготовка контейнера перед запуском Gunicorn.
set -euo pipefail

python manage.py migrate --noinput
python manage.py collectstatic --noinput

if [[ "${IMPORT_JSON_ON_START:-0}" == "1" ]]; then
    python manage.py import_json --if-empty
fi

exec "$@"
