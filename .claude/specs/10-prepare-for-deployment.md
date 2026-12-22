# Spec: Prepare for Deployment

## Overview
Steps 1 to 9 built every feature of Spendly, but the app only runs the way a
developer runs it: `python app.py` starts Flask's development server with the
debugger on, the session key falls back to the hard-coded string
`"dev-only-change-me"`, the SQLite file is always written next to the code,
every fresh database is seeded with a demo account whose password
(`demo123`) is printed in the specs, and no form carries a CSRF token. Each
of those is fine on a laptop and unsafe or broken on a public host. Step 10
adds no user-facing feature. It makes the same code safe to run on a hosting
service: settings come from environment variables, a production mode refuses
to start without a real secret key, the app is served by a production WSGI
server, the session cookie is marked `Secure`, every POST form is protected
by a CSRF token, the demo account is not created in production, visitors see
styled 400, 404 and 500 pages instead of bare error text, and the host gets a
health-check URL. Local development (`python app.py` on port 5001 with debug
on) and the test suite keep working exactly as before. Actually deploying to
a particular host is not part of this step; it only makes the repository
ready for one.

## Depends on
- Step 1: Database setup (`DB_PATH`, `get_db()`, `init_db()`, `seed_db()`)
- Step 3: Login / Logout (the session cookie and `app.secret_key`)
- Steps 2 to 9 being complete: no placeholder routes remain, so every route
  that will be public is finished, and every POST form exists

## Routes
One new route:
- `GET /health` — answers `200` with the plain-text body `ok` after running
  `SELECT 1` through `get_db()`; answers `503` with the body `unavailable` if
  the database cannot be opened — public. It is a GET and needs no CSRF
  token.

No existing route changes its name, path or methods. Every existing POST
(`/register`, `/login`, `/expenses/add`, `/expenses/<id>/edit`,
`/expenses/<id>/delete`) now also requires a valid CSRF token and answers
HTTP 400 without one.

## Database changes
No database changes. No table, column or constraint is added.

Two things around the database change, neither of them the schema:
- **Where the file lives.** `database/db.py` reads the environment variable
  `DATABASE_PATH`; when it is set and not empty, `DB_PATH` is that path,
  otherwise it stays `expense-tracker/expense_tracker.db` as today. A host
  with a persistent disk points `DATABASE_PATH` at it.
- **Seeding.** `seed_db()` itself does not change. `app.py` calls it only in
  development mode. In production mode only `init_db()` runs, so a fresh
  production database has the tables and no users.

## Configuration
A new module `config.py` holds one pure function,
`load_config(environ)`, which takes a mapping (the app passes `os.environ`)
and returns a dict of settings. It reads nothing else and has no side
effects, so it can be tested without re-importing `app`.

| Variable | Meaning | Development default | Production |
|---|---|---|---|
| `SPENDLY_ENV` | `development` or `production` (case-insensitive) | `development` | must be set to `production` |
| `SECRET_KEY` | signs the session cookie and the CSRF tokens | `dev-only-change-me` | required; see below |
| `DATABASE_PATH` | path of the SQLite file | `expense-tracker/expense_tracker.db` | optional; same default |
| `PORT` | port to listen on | `5001` (for `python app.py`) | read by the start command |

`load_config()` returns `ENV`, `SECRET_KEY`, `SESSION_COOKIE_SECURE`
(`True` only in production), `SEED_DEMO_DATA` (`True` only in development),
`DEBUG` (`True` only in development) and `PORT` (an int).

It raises `RuntimeError` with a message that names the variable when:
- `SPENDLY_ENV` is anything other than `development` or `production`
- in production, `SECRET_KEY` is missing, empty, shorter than 32 characters,
  or equal to the development fallback
- `PORT` is not a whole number between 1 and 65535

`DATABASE_PATH` is read in `database/db.py`, not in `config.py`, because
`tests/conftest.py` replaces `db.DB_PATH` before it imports `app` and that
must keep working.

## CSRF protection
- `app.py` enables Flask-WTF's `CSRFProtect` for the whole app. It checks
  every POST; the app has no PUT, PATCH or DELETE routes.
- Every POST form carries
  `<input type="hidden" name="csrf_token" value="{{ csrf_token() }}">`:
  register, login, add expense, edit expense and delete expense. The add and
  edit pages get it from the shared partial `_expense_fields.html`.
- A POST with a missing, wrong or expired token answers HTTP 400 with the
  styled page `400.html`, and changes nothing: no user is created, no session
  is started, no expense is added, changed or removed.
- The app does not use Flask-WTF's form classes; validation stays in
  `validate_registration()` and `validate_expense()`.
- `/logout` stays a GET link, as it is today, so it carries no token. Making
  it a POST is out of scope.
- `tests/conftest.py` sets `WTF_CSRF_ENABLED = False` in the `app` fixture, so
  every existing test passes unchanged. The CSRF tests turn it back on.

## Templates
- **Create:** `templates/404.html`
  - Extends `base.html`; title "Page not found — Spendly".
  - A heading "Page not found", one sentence saying the page does not exist
    or is not yours to see, and a link to `url_for('landing')` (and, when
    `session.get('user_id')` is set, a link to `url_for('profile')`).
- **Create:** `templates/400.html`
  - Extends `base.html`; title "Request not accepted — Spendly".
  - Same layout as `404.html`: a heading "Request not accepted", one sentence
    saying the form had expired or was not sent from Spendly and asking the
    visitor to go back and try again, and a link to `url_for('landing')`.
- **Create:** `templates/500.html`
  - Extends `base.html`; title "Something went wrong — Spendly".
  - A heading "Something went wrong", one sentence asking the visitor to try
    again, and a link to `url_for('landing')`. It shows no error detail.
- **Modify:** `templates/register.html`, `templates/login.html`,
  `templates/delete_expense.html` and `templates/_expense_fields.html` — add
  the hidden `csrf_token` input inside the form. Nothing else changes.

## Files to change
- `app.py`
  - Build the settings with `load_config(os.environ)` and apply them:
    `app.secret_key`, `SESSION_COOKIE_SECURE`, and keep
    `SESSION_COOKIE_SAMESITE = "Lax"`; set `SESSION_COOKIE_HTTPONLY = True`
    explicitly.
  - Enable `CSRFProtect`.
  - Call `init_db()` always and `seed_db()` only when `SEED_DEMO_DATA` is
    true.
  - Add the `health()` view for `/health`.
  - Add `@app.errorhandler(404)`, `@app.errorhandler(500)` and
    `@app.errorhandler(CSRFError)` that render the three new templates with
    the matching status code (404, 500, 400). Every existing `abort(404)`
    then shows the styled page; the status codes do not change.
  - The `__main__` block becomes
    `app.run(debug=settings["DEBUG"], port=settings["PORT"])`, so
    `python app.py` never runs with the debugger on in production mode.
- `database/db.py` — `DB_PATH` honours `DATABASE_PATH`.
- `requirements.txt` — add the production server and Flask-WTF (see "New
  dependencies").
- `templates/register.html`, `templates/login.html`,
  `templates/delete_expense.html`, `templates/_expense_fields.html` — the
  CSRF token input.
- `static/css/style.css` — a new "Error pages" section with the `error-`
  prefix for the 400, 404 and 500 pages.
- `.gitignore` (in `expense-tracker/`) — no rule is removed; add `*.db` so a
  database created through `DATABASE_PATH` inside the folder is never
  committed.
- `tests/conftest.py` — turn CSRF off by default in the `app` fixture.
- `CLAUDE.md` — describe Step 10: `config.py` and the environment variables,
  the production start command, `/health`, the error pages, CSRF protection,
  that the demo user is seeded only in development, and the new test files.

The `__MACOSX/` folder is not touched: it stays tracked and exactly as it is.

## Files to create
- `config.py` — `load_config(environ)`
- `Procfile` (in `expense-tracker/`) — one line:
  `web: waitress-serve --listen=0.0.0.0:$PORT app:app`
- `templates/400.html`
- `templates/404.html`
- `templates/500.html`
- `README.md` (in `expense-tracker/`) — how to run locally, the table of
  environment variables, how to generate a secret key
  (`python -c "import secrets; print(secrets.token_hex(32))"`), the
  production start command, the note that the host's root directory must be
  `expense-tracker/`, and the SQLite caveat below
- `tests/test_config.py` — unit tests for `load_config()`
- `tests/test_deployment.py` — route tests for `/health` and the error pages
- `tests/test_csrf.py` — route tests for CSRF protection

## New dependencies
- `waitress` (pinned to the current release in `requirements.txt`) — a
  pure-Python production WSGI server. It is chosen over gunicorn because it
  also runs on Windows, so the exact production command can be tried on the
  development machine. If the chosen host requires gunicorn, swapping it is a
  change to `requirements.txt` and the `Procfile` only.
- `Flask-WTF` (pinned) — used only for `CSRFProtect` and `csrf_token()`. It
  brings in `WTForms` as its own dependency.

No other new packages: no python-dotenv, no Flask-Talisman.

## Rules for implementation
- No SQLAlchemy or ORMs — raw `sqlite3` via `get_db()` only
- Parameterised queries only — never string-format a value into SQL
- Passwords hashed with werkzeug (no changes to auth in this step)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- No inline styles and no new JavaScript
- **Development stays the default.** With no environment variables set,
  `python app.py` behaves exactly as today: port 5001, debug on, demo user
  seeded, fallback secret key. Nothing about local work gets harder.
- **Production fails closed.** With `SPENDLY_ENV=production` and no valid
  `SECRET_KEY`, importing `app` raises `RuntimeError`; the server does not
  start with a guessable key. The error message names the variable and never
  prints a key's value.
- No secret is written into any tracked file. The development fallback key
  stays, and is rejected in production.
- `debug` is never true in production, whichever way the app is started.
- The demo user (`demo@spendly.com` / `demo123`) is never created in
  production. An existing database is never modified to remove it; that is
  out of scope.
- `load_config()` takes its mapping as an argument and does not read
  `os.environ` itself.
- `/health` reveals nothing beyond `ok` / `unavailable`: no version, path,
  row count or exception text. It does not create a session.
- CSRF protection is on in development and in production; only the test
  fixture turns it off. No view is exempted from it.
- The CSRF check runs before the view, so a rejected POST never reaches the
  validation or the database.
- Anything that changes data still happens only on POST, as before; the
  token is added to that rule, it does not replace it.
- The 500 page shows no exception text or traceback. The 404 page is the
  same for an id that does not exist and for another user's expense, as
  before.
- The error handlers keep the status codes: 400, 404 and 500.
- Every existing test passes unchanged. `tests/conftest.py` keeps overriding
  `db.DB_PATH` before importing `app`; tests run in development mode and
  never touch the real `expense_tracker.db`.
- Existing route names and URL shapes do not change.
- SQLite stays the database. The README must say plainly that on a host
  without a persistent disk the data is lost on every redeploy, and that
  `DATABASE_PATH` should point at a persistent volume.
- Out of scope: security headers (CSP, HSTS), `ProxyFix`, rate limiting,
  logging configuration, a `login_required` decorator, a POST logout, Docker,
  CI, splitting dev and production requirements, moving to PostgreSQL, and
  the deployment itself.

## Tests to write

### Unit tests (`tests/test_config.py`)
- An empty mapping gives development settings: `ENV == "development"`,
  `DEBUG` true, `SEED_DEMO_DATA` true, `SESSION_COOKIE_SECURE` false,
  `PORT == 5001`, the fallback secret key
- `SPENDLY_ENV=production` with a 64-character `SECRET_KEY` gives `DEBUG`
  false, `SEED_DEMO_DATA` false, `SESSION_COOKIE_SECURE` true and that key
- `SPENDLY_ENV` is case-insensitive (`Production`)
- Production with no `SECRET_KEY`, an empty one, a 31-character one, or the
  development fallback raises `RuntimeError` mentioning `SECRET_KEY`
- The error message does not contain the rejected key
- An unknown `SPENDLY_ENV` (`staging`) raises `RuntimeError`
- `PORT=8080` gives `8080`; `PORT=abc`, `PORT=0` and `PORT=70000` raise
  `RuntimeError`
- `load_config()` does not change the mapping it is given

### Route tests (`tests/test_deployment.py`)
- `GET /health` returns 200, body `ok`, content type `text/plain`, signed
  out and signed in, and sets no session cookie
- `GET /health` returns 503 and `unavailable` when `get_db()` raises
  `sqlite3.Error`
- A URL that does not exist returns 404 and the styled page ("Page not
  found", a link to `/`)
- `GET /expenses/<id>/edit` for another user's expense still returns 404 and
  now shows the styled page
- The 404 page shows a link to `/profile` only when signed in
- A view that raises an exception returns 500 and the styled page, with no
  exception text in the body (with `PROPAGATE_EXCEPTIONS` off for that test)
- With `db.DB_PATH` pointing at a fresh file and `SEED_DEMO_DATA` false,
  `init_db()` alone leaves the `users` table empty
- `DATABASE_PATH` set in the environment is what `database.db` uses for
  `DB_PATH` (checked by reloading the module in a subprocess or with
  `importlib.reload`, restoring it afterwards)

### Route tests (`tests/test_csrf.py`)
All with `WTF_CSRF_ENABLED` turned on for the test.
- The register, login, add-expense, edit-expense and delete-expense pages
  each render a hidden `csrf_token` input with a non-empty value
- `POST /register` without a token returns 400 with the styled page
  ("Request not accepted") and creates no user
- `POST /login` without a token returns 400 and starts no session
- `POST /expenses/add` without a token returns 400 and adds no row
- `POST /expenses/<id>/edit` without a token returns 400 and leaves the row
  unchanged
- `POST /expenses/<id>/delete` without a token returns 400 and leaves the
  row in place
- A POST with a wrong token returns 400
- With the token taken from the form, each of the five POSTs works as it
  does today (registration redirects to `/login`, login to `/profile`, and
  the three expense forms to `/profile` with their flash message)
- `GET /health` and `GET /profile` need no token
- With CSRF off (the fixture default), a POST without a token still works,
  which is what keeps the existing tests valid

## Definition of done
- [ ] With no environment variables set, `python app.py` serves http://localhost:5001 with debug on, and signing in as demo@spendly.com / demo123 works as before
- [ ] `pytest` passes: every existing test unchanged, plus the new ones
- [ ] With `SPENDLY_ENV=production` and no `SECRET_KEY`, `python app.py` exits with an error that names `SECRET_KEY`
- [ ] With `SPENDLY_ENV=production` and `SECRET_KEY=dev-only-change-me`, it exits with the same kind of error
- [ ] With `SPENDLY_ENV=production`, a generated `SECRET_KEY`, `PORT=8000` and `DATABASE_PATH` pointing at a new file, `waitress-serve --listen=0.0.0.0:8000 app:app` starts and http://localhost:8000 shows the landing page
- [ ] In that production run, the database file is created at `DATABASE_PATH`, and signing in as demo@spendly.com / demo123 fails with "Invalid email or password."
- [ ] In that production run, registering a new account, signing in, and adding, editing and deleting an expense all work
- [ ] In that production run, the session cookie's `Set-Cookie` header carries `Secure`, `HttpOnly` and `SameSite=Lax`
- [ ] http://localhost:8000/health shows `ok`
- [ ] Visiting `/no-such-page` shows the styled "Page not found" page with the navbar and footer, with status 404
- [ ] Visiting `/expenses/999999/edit` while signed in shows the same styled page
- [ ] In the production run, no page ever shows the Werkzeug debugger or a traceback
- [ ] Viewing the source of the register, login, add-expense, edit-expense and delete-expense pages shows a hidden `csrf_token` input in each form
- [ ] Removing the `csrf_token` input in the browser's developer tools and submitting the login form shows the styled "Request not accepted" page with status 400, and does not sign in
- [ ] `curl -X POST http://localhost:5001/expenses/1/delete` (no token) answers 400 and the expense is still listed
- [ ] `git ls-files` lists no `.db` file
- [ ] `expense-tracker/README.md` lists every environment variable, the start command and the SQLite persistence caveat
- [ ] `CLAUDE.md` describes Step 10
