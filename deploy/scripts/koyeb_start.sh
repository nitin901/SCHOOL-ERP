#!/usr/bin/env sh
set -eu

python manage.py migrate --noinput --settings=config.settings.prod

if [ "${SEED_DEMO_DATA:-False}" = "True" ]; then
    python manage.py seed_school_erp --settings=config.settings.prod || true
fi

exec gunicorn config.wsgi:application \
    --bind "0.0.0.0:${PORT:-8000}" \
    --workers 2 \
    --threads 2 \
    --timeout 60 \
    --access-logfile - \
    --error-logfile -
