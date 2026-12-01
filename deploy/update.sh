#!/bin/bash
# Update the live site on PythonAnywhere after pushing to GitHub.
# Run in a PythonAnywhere Bash console:   bash ~/gig263/deploy/update.sh
set -euo pipefail

cd "$HOME/gig263"
PY="$HOME/.virtualenvs/gig263/bin/python"

echo "== Pulling the latest code"
git pull --ff-only

echo "== Installing requirements"
if grep -q '^DATABASE_URL=mysql' .env 2>/dev/null; then
    "$PY" -m pip install -q -r requirements-mysql.txt
else
    "$PY" -m pip install -q -r requirements.txt
fi

echo "== Migrating the database"
"$PY" manage.py migrate --noinput

echo "== Collecting static files"
"$PY" manage.py collectstatic --noinput -v0

echo "== Checking settings"
"$PY" manage.py check --deploy --fail-level ERROR

echo "== Reloading the web app"
WSGI_FILE="/var/www/$(echo "$USER" | tr '[:upper:]' '[:lower:]')_pythonanywhere_com_wsgi.py"
if [ -f "$WSGI_FILE" ]; then
    touch "$WSGI_FILE"
    echo "Reloaded. Open https://$USER.pythonanywhere.com/ to check."
else
    echo "Couldn't find $WSGI_FILE. Press the green Reload button on the Web tab instead."
fi
