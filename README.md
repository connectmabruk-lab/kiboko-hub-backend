# Kiboko Hub API

Flask API for the Kiboko Hub website. This repository contains the backend only; the React frontend is maintained in the separate `kiboko-hub` repository.

## Requirements

- Python 3.11+
- PostgreSQL for production, or SQLite for local development

## Local setup

From the backend repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
```

Set unique, random `SECRET_KEY` and `JWT_SECRET_KEY` values in `.env`. Configure `DATABASE_URL` and `FRONTEND_ORIGIN` for your environment. Never commit `.env` or put backend secrets in the frontend repository.

Initialize or migrate the schema and seed the public service/homepage defaults:

```bash
flask --app run.py db upgrade
flask --app run.py seed
```

Create the first administrator interactively; do not put the password in a command or source file:

```bash
flask --app run.py create-admin
```

The first sign-in requires a password change. Start the local server:

```bash
python run.py
```

The API listens on `http://127.0.0.1:5000`.

## Configuration

See `.env.example` for the variable names. The backend loads `.env` from its repository root. Production should set:

- `FLASK_DEBUG=false`
- `SECRET_KEY` and `JWT_SECRET_KEY` to distinct random values of at least 32 characters
- `DATABASE_URL` to the managed PostgreSQL connection URL
- `FRONTEND_ORIGIN` to the exact deployed frontend origin
- `ADMIN_EMAIL` to the administrator's confirmed address

Set `CONTACT_EMAIL`, `INSTAGRAM_URL`, and `LINKEDIN_URL` only to verified destinations. Environment variables must be configured in the hosting provider; `.env` is excluded from Git.

## Health check and tests

```bash
curl -i http://127.0.0.1:5000/api/health
.venv/bin/python -m pytest -q
.venv/bin/python -m pip check
```

The health endpoint is `GET /api/health`. Database schema changes are managed through Flask-Migrate under `migrations/`; take a provider-side database backup before applying migrations to a populated production database.

Customer registration and authentication are available at `/api/users/register`, `/api/users/login`, `/api/users/me`, and `/api/users/logout`. Admin APIs support the dashboard, inquiries, rates, customer activation, notifications, media, and site settings. The registration/admin migration is tested against a temporary SQLite database with pre-existing records; run `pytest -q tests/test_migrations.py` to check it.

## Deploying to Render

1. Create a Render Web Service for this repository.
2. Set the build command:

   ```bash
   python -m pip install --upgrade pip && python -m pip install -r requirements.txt
   ```

3. Set the start command:

   ```bash
   gunicorn --bind 0.0.0.0:$PORT wsgi:app
   ```

4. Add the production environment variables listed above in Render. Use a managed PostgreSQL database.
5. After backing up and confirming the target database, run `flask --app run.py db upgrade` followed by `flask --app run.py seed` as a one-time deployment/pre-deploy step.
6. After deploying, open the Render Shell and run `flask --app run.py create-admin` to establish administrator access.

Project image uploads default to the local instance directory. Configure durable storage before relying on uploads across production restarts.
