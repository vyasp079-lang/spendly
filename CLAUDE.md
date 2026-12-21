# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Spendly — a Flask expense tracker built step by step as a teaching project. The app lives in `expense-tracker/`. The git root also holds a `.venv/` and a leftover `__MACOSX/` folder from unzipping. Ignore `__MACOSX/`.

Many routes and modules are deliberately left as placeholders with comments like "coming in Step N" or "Students will write this file in Step 1". Build features in that step order, and keep the existing route names and URL shapes, because templates link to them with `url_for(...)`.

## Commands

Run these from `expense-tracker/` using the venv at the repo root (`../.venv/Scripts/python` on Windows):

- Install: `pip install -r requirements.txt` (Flask 3.1, pytest, pytest-flask)
- Run the dev server: `python app.py`. It serves at http://localhost:5001 with debug on.
- Run tests: `pytest`. Run a single test with `pytest path/to/test_file.py::test_name`. There are no tests yet; pytest-flask is installed for when they're added and needs an `app` fixture in `conftest.py`.

## Architecture

- `app.py` holds a single Flask `app` object with every route. There are no blueprints and no app factory. The routes for `/`, `/terms` and `/privacy` only render templates. `/register` is complete (Step 2): it accepts GET and POST, validates the input with `validate_registration()`, creates the user, and redirects to `/login` with a flash message. `/login` and `/logout` are complete (Step 3): `/login` accepts GET and POST, checks the password with `check_password_hash`, stores `user_id` and `user_name` in the session, and redirects to `/profile`; `/logout` clears the session and redirects to `/login` with a flash message. Both `/login` and `/register` redirect a signed-in user to `/profile`. `/profile` is a design-only page (Step 4): it redirects a signed-out visitor to `/login` with an inline `session.get("user_id")` check, and renders `profile.html` from hardcoded sample data built in the view (user card, three stats, transaction table, category breakdown). It makes no database queries; Step 5 replaces the hardcoded data with the signed-in user's own. There is no `login_required` decorator. The routes for `/expenses/add|<id>/edit|<id>/delete` return placeholder strings.
- `database/db.py` is complete for Steps 1 and 2. It provides `get_db()`, which returns a SQLite connection with `row_factory` set and foreign keys enabled, `init_db()` (creates the `users` and `expenses` tables with `CREATE TABLE IF NOT EXISTS`), `seed_db()` (adds a demo user and sample expenses only when `users` is empty), `get_user_by_email()` and `create_user()` (hashes the password with werkzeug). `app.py` calls `init_db()` and `seed_db()` at startup. The SQLite file `expense_tracker.db` is gitignored.
- `.claude/specs/` holds one spec per step (`NN-name.md`) and `.claude/plans/` the matching plan. `.claude/commands/` holds the custom slash commands `/seed-user`, `/seed-expenses` and `/create-spec`.
- `templates/`: every page extends `base.html`, which supplies the navbar (it shows the user's name and "Sign out" when `session.get('user_id')` is set, and "Sign in" and "Get started" otherwise), the footer (with the Terms and Privacy links), the Google Fonts (DM Serif Display and DM Sans) and `static/js/main.js`. Pages fill in the `title`, `head`, `content` and `scripts` blocks.
- `static/css/style.css` is the single stylesheet for every page. The profile page's rules sit in one "Profile page" section and all use the `profile-` prefix; category badges are `profile-badge-<category in lowercase>`. `static/js/main.js` is plain JavaScript written as self-contained IIFEs that return early when their elements aren't on the page (for example, the landing-page video modal).
- The app is aimed at Indian users: amounts are in rupees (₹).

## Conventions

- Commit messages use an area prefix, for example `landing: add privacy policy page and route`.
