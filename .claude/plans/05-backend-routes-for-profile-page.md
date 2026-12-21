# Plan: Step 5 — Backend Connection for the Profile Page

## Context
- Follows `.claude/specs/05-backend-routes-for-profile-page.md` on branch `feature/backend-routes-for-profile-page`.
- No new routes, no schema changes, no new packages. `GET /profile` switches from hardcoded data to the signed-in user's rows.
- First action once approved: save this plan to `.claude/plans/05-backend-routes-for-profile-page.md`.

## Decisions to confirm
- **Helpers return raw values**: floats for amounts and ISO strings for dates. `app.py` formats them (`₹1,850.00`, `5 Dec 2026`), which keeps the spec's `total == 5149.0` test simple.
- **Parallel work uses part files**: three agents editing `queries.py` and `test_queries.py` at once would overwrite each other. Each agent writes its own temporary module and test file; I merge them into the two spec files and delete the parts.
- **"Total spent" note becomes "All time"**: the spec keeps the label but is silent on the note, and the query is not month-limited. The other notes are "Across N categories" and "₹X spent".
- **One small CSS rule**: the empty-state message needs a `.profile-empty` class in `style.css`, which the spec's file list omits.

## Phase 1 — Scaffolding (main agent)
- `database/queries.py`: `get_user_by_id()` returning `name`, `email`, `initials` (first letters of the first two words), `member_since`, or `None`.
- `tests/conftest.py`:
  - Put `expense-tracker/` on `sys.path`.
  - Point `database.db.DB_PATH` at a temp file before importing `app`, because `app.py` runs `init_db()` and `seed_db()` at import time.
  - Per-test fixture: fresh temp database, `init_db()`, `seed_db()`.
  - `app` and `client` fixtures, plus a helper that creates a second user with no expenses.

## Phase 2 — Three parallel subagents
Each gets the spec, the fixture names, the return shape and its own two files, and runs only its own tests.
- **Subagent 1 — summary stats**: `get_summary_stats()` returning `total_spent`, `transaction_count`, `category_count`, `top_category`, `top_category_total`. Tests: seed user gives 5149.0, 8 and "Bills"; empty user gives zeros and `None`.
- **Subagent 2 — transactions**: `get_recent_transactions(user_id, limit=10)` ordered `date DESC, id DESC`. Tests: 8 rows newest first; only the given user's rows; `limit` respected.
- **Subagent 3 — category breakdown**: `get_category_breakdown()` with `name`, `total`, whole-number `percent`, rounding remainder given to the largest category. Tests: 7 categories by total descending; percentages sum to 100; empty list for no expenses.
- All SQL uses `?` placeholders, filters by `user_id`, and closes the connection in `finally`.

## Phase 3 — Integrate (main agent)
- Merge the three functions into `database/queries.py` and the tests into `tests/test_queries.py`; add the `get_user_by_id` tests; delete the part files.
- `app.py`:
  - Add `format_rupees()` and `format_date()` to the Helpers section (no `%-d`, which fails on Windows).
  - Rebuild `profile()` from the four helpers, keeping the `user`, `stats`, `transactions`, `categories` shapes.
  - Unknown session user: `session.clear()` and redirect to `/login`.
  - No expenses: `₹0.00`, `0`, top category "—". Empty description shows "—".
  - Remove all hardcoded sample data.
- `templates/profile.html`: "No expenses yet." in place of the table and the breakdown list when empty.
- `tests/test_profile.py`: the eight route tests from the spec, signing in through `POST /login`.
- `CLAUDE.md`: `/profile` reads live data (Step 5); mention `database/queries.py` and `tests/`; drop "There are no tests yet".

## Verification
- `../.venv/Scripts/python -m pytest tests/ -v` from `expense-tracker/`: all pass, and `expense_tracker.db` is not modified by the run.
- Run the app, sign in as `demo@spendly.com` / `demo123`: ₹5,149.00, 8 transactions, Bills, 8 rows, 7 categories summing to 100%.
- Register a new user: own name and email, ₹0.00, 0, "—", empty messages, no error.
- Signed out: `/profile` redirects to `/login`.

## Not included
- No commit or push unless you ask.
- No `login_required` decorator, pagination or month filter.
