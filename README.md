# Gig263

Live events in Zimbabwe: gigs, club nights, festivals, comedy, braais, family days and arts. Built with Django 5.2.

The project brief, working rules and decisions log are in [`CLAUDE.md`](CLAUDE.md). The design spec is in [`design/SPEC.md`](design/SPEC.md).

## Local setup (Windows PowerShell)

You need Python 3.12 or newer ([python.org](https://www.python.org/downloads/); tick "Add python.exe to PATH" during install).

```powershell
git clone https://github.com/TinoTheo/gig263.git
cd gig263
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py seed_events
python manage.py runserver
```

Open http://127.0.0.1:8000/admin/ and sign in with the superuser you just created.

If `Activate.ps1` is blocked with "running scripts is disabled on this system", run this once, then activate again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

By default the app uses a local SQLite file (`db.sqlite3`), so no database server is needed. To use Postgres or MySQL locally instead, install `requirements-postgres.txt` or `requirements-mysql.txt` and set `DATABASE_URL` in `.env` (see `.env.example`).

## Configuration

All settings come from environment variables (or `.env` locally):

| Variable | Purpose | Default |
|---|---|---|
| `DEBUG` | Development mode | `false` |
| `SECRET_KEY` | Django secret; required when `DEBUG` is off | (none) |
| `SITE_NAME` | Product name shown everywhere | `Gig263` |
| `ALLOWED_HOSTS` | Comma-separated host names | `localhost,127.0.0.1` |
| `CSRF_TRUSTED_ORIGINS` | Comma-separated origins, e.g. `https://you.pythonanywhere.com` | (none) |
| `DATABASE_URL` | `sqlite:///…`, `mysql://…` or `postgres://…` | SQLite file |
| `MEDIA_ROOT` | Where uploaded posters are stored | `./media` |

## Deploying

See [`docs/DEPLOY-PYTHONANYWHERE.md`](docs/DEPLOY-PYTHONANYWHERE.md) for a step-by-step guide to the free PythonAnywhere plan.

## Running the tests

```powershell
python manage.py test
```
