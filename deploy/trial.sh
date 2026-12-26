#!/bin/sh
# Starts the trial container: a fresh database with made-up people, then the web application.
set -e
export DJANGO_SETTINGS_MODULE=config.settings_trial
new_secret() { python -c "import secrets; print(secrets.token_urlsafe($1))"; }

[ -n "$DJANGO_SECRET_KEY" ] || export DJANGO_SECRET_KEY="$(new_secret 48)"
if [ -z "$TRIAL_PASSWORD" ]; then
    export TRIAL_PASSWORD="$(new_secret 9)"
    echo "TRIAL_PASSWORD is not set. Until the next restart the password is: $TRIAL_PASSWORD"
fi
rm -f /tmp/trial.sqlite3
python manage.py migrate --noinput -v0
python manage.py demo
# One process, because the counters against password guessing live in its memory.
exec gunicorn config.wsgi --bind "0.0.0.0:${PORT:-8080}" --workers 1 --threads 4 --timeout 120 \
    --worker-tmp-dir /tmp --no-control-socket
