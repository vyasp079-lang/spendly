# Plan: Step 10 — Prepare for Deployment

Implements `.claude/specs/10-prepare-for-deployment.md` on branch `feature/prepare-for-deployment`.
Paths are inside `expense-tracker/` unless they start with `.claude/` or say "repo root".

## Step 0: fix the spec file first
- The spec file now holds only your two-change note; the spec text itself is gone from disk.
- Restore the spec from this session and apply the two changes to it:
  - `__MACOSX/` is left exactly as it is: no untracking, no root `.gitignore`, no done item.
  - CSRF protection is in scope, with Flask-WTF, and gets its own done items.
- Copy this plan to `.claude/plans/10-prepare-for-deployment.md`, as you asked.

## Approach
- Development stays the default: no variables set means port 5001, debug on, demo user seeded.
- `SPENDLY_ENV=production` fails closed without a real `SECRET_KEY`, turns debug off and skips the demo seed.
- All settings come from one pure function, so they are testable without re-importing `app`.

## Steps
1. **`config.py`** (new): `load_config(environ)` returns `ENV`, `SECRET_KEY`, `SESSION_COOKIE_SECURE`, `SEED_DEMO_DATA`, `DEBUG`, `PORT`.
   Raises `RuntimeError` naming the variable for a bad `SPENDLY_ENV`, `SECRET_KEY` or `PORT`; never prints a key.
2. **`database/db.py`**: `DB_PATH` uses `DATABASE_PATH` when set and not empty, else today's path.
3. **`app.py` setup**: apply `load_config(os.environ)`; set `SESSION_COOKIE_HTTPONLY`; keep `SameSite=Lax`.
   Always call `init_db()`; call `seed_db()` only when `SEED_DEMO_DATA` is true.
4. **`app.py` CSRF**: `CSRFProtect(app)` from Flask-WTF, covering every POST.
5. **`app.py` routes and handlers**: add `GET /health` (`ok` / 503 `unavailable`, no session).
   Add handlers for 404, 500 and `CSRFError` (400), each rendering its template with the same status.
6. **`app.py` `__main__`**: `app.run(debug=settings["DEBUG"], port=settings["PORT"])`.
7. **Forms**: add the hidden `csrf_token` input to `register.html`, `login.html`, `delete_expense.html` and `_expense_fields.html` (shared by add and edit).
8. **Error templates** (new): `400.html`, `404.html`, `500.html`, all extending `base.html`, no error detail shown.
9. **`static/css/style.css`**: new "Error pages" section, `error-` prefix, CSS variables only.
10. **`requirements.txt`**: add pinned `waitress` and `Flask-WTF`.
11. **`Procfile`** (new): `web: waitress-serve --listen=0.0.0.0:$PORT app:app`.
12. **`.gitignore`**: add `*.db`.
13. **`README.md`** (new): local run, environment variables, key generation, start command, host root directory, SQLite persistence caveat.

## Tests
14. **`tests/conftest.py`**: set `WTF_CSRF_ENABLED=False` in the `app` fixture, so existing tests pass unchanged.
15. **`tests/test_config.py`** (new): the `load_config()` cases listed in the spec.
16. **`tests/test_deployment.py`** (new): `/health`, the 404 and 500 pages, no seed in production, `DATABASE_PATH`.
17. **`tests/test_csrf.py`** (new): with CSRF on, each of the five forms renders a token; a POST without one gets the styled 400 and changes nothing; a POST with one works.

## Finish
18. Run `pytest`, then try the production command locally with waitress against a throwaway `DATABASE_PATH`.
19. Update `CLAUDE.md` for Step 10, including that CSRF tokens now exist.

## Decision for you
- `/logout` stays as it is (not a POST form), so it gets no token; say if you want it changed.
