# Spendly

A Flask expense tracker. Amounts are in rupees (₹).

## Run locally

From this folder, with the virtual environment at the repo root:

    pip install -r requirements.txt
    python app.py

The app serves http://localhost:5001 with debug on. A new database is seeded
with a demo account: `demo@spendly.com` / `demo123`. Run the tests with
`pytest`.

## Environment variables

With none set, the app runs in development mode.

- `SPENDLY_ENV`: `development` (default) or `production`. Production turns
  debug off, marks the session cookie `Secure`, does not create the demo
  account, and requires `SECRET_KEY`.
- `SECRET_KEY`: signs the session cookie and the CSRF tokens. Required in
  production, at least 32 characters; the app refuses to start without it.
  Generate one with:

      python -c "import secrets; print(secrets.token_hex(32))"

  Set it in the host's settings. Never commit it.
- `DATABASE_PATH`: where the SQLite file is kept. Default:
  `expense_tracker.db` in this folder.
- `PORT`: the port to listen on. Default `5001` for `python app.py`; hosts
  usually set it themselves.

## Deploy

1. Set the host's root directory to `expense-tracker/` (this folder), which
   holds `requirements.txt` and the `Procfile`.
2. Install with `pip install -r requirements.txt`.
3. Set `SPENDLY_ENV=production` and `SECRET_KEY`.
4. Start with the command in the `Procfile`:

       waitress-serve --listen=0.0.0.0:$PORT app:app

5. Point the host's health check at `/health`, which answers `ok`.

The app must be served over HTTPS in production: the session cookie is marked
`Secure`, so signing in does not work over plain HTTP (except on `localhost`,
which browsers treat as secure).

To try the production setup on Windows (PowerShell):

    $env:SPENDLY_ENV = "production"
    $env:SECRET_KEY = python -c "import secrets; print(secrets.token_hex(32))"
    $env:DATABASE_PATH = "$env:TEMP\spendly-prod.db"
    waitress-serve --listen=0.0.0.0:8000 app:app

## The database is a file

Spendly stores everything in one SQLite file. On a host without a persistent
disk, that file is deleted on every redeploy or restart, and all accounts and
expenses are lost with it. Attach a persistent disk and set `DATABASE_PATH`
to a path on it. Run a single instance: several instances would each have
their own file.

A production database starts with no users; register an account to begin.
