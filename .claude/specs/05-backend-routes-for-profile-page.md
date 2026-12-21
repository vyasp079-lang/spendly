# Spec: Backend Connection

## Overview
Step 5 replaces all hardcoded data in the `/profile` route with live queries
against the SQLite database. The profile page currently renders a static demo
user, fixed summary stats, a hand-typed transaction list, and a hardcoded
category breakdown. This step wires those four sections to real data so that
every logged-in user sees their own expenses. Three parallel subagents handle
the three independent data concerns — transaction history, summary stats, and
category breakdown — before being integrated into the single `/profile` route.

## Depends on
- Step 1: Database setup (tables and `get_db()` exist)
- Step 2: Registration (users are stored in the database)
- Step 3: Login / Logout (`session["user_id"]` is set on login)
- Step 4: Profile page static UI (template already renders all four sections)

## Routes
No new routes. The existing `GET /profile` route is modified:
- `GET /profile` — render the profile page with the logged-in user's real data — logged-in only (redirect to `/login` if not authenticated)

## Database changes
No database changes. The existing `users` and `expenses` tables are sufficient.

## Query helpers to add
Create `database/queries.py` with four functions. Each one takes `user_id`,
opens a connection with `get_db()`, and closes it in `finally`.

- `get_user_by_id(user_id)` — returns a dict with `name`, `email`, `initials`
  (first letter of the first two words of the name, uppercase) and
  `member_since` (from `created_at`, formatted like "December 2026").
  Returns `None` if the user does not exist.
- `get_summary_stats(user_id)` — returns `total_spent` (float),
  `transaction_count` (int), `category_count` (int), `top_category` (name or
  `None`) and `top_category_total` (float).
- `get_recent_transactions(user_id, limit=10)` — returns a list of dicts with
  `date`, `description`, `category`, `amount`, ordered newest date first
  (ties broken by newest `id` first).
- `get_category_breakdown(user_id)` — returns a list of dicts with `name`,
  `total` and `percent`, ordered by total descending. `percent` is a whole
  number; the percentages must add up to exactly 100 (give any rounding
  remainder to the largest category). Returns an empty list when the user has
  no expenses.

## Templates
- Create: none
- Modify: none expected. `templates/profile.html` already reads `user`,
  `stats`, `transactions` and `categories`. Keep these four variable names and
  their keys unchanged. The only allowed template change is an empty-state
  message when `transactions` or `categories` is empty.

## Files to change
- `app.py` — in `profile()`, remove the hardcoded `user`, `stats`,
  `transactions` and `categories` blocks and build them from the query helpers
  using `session["user_id"]`. If the user id in the session no longer exists
  in the database, clear the session and redirect to `/login`.
- `CLAUDE.md` — update the description of `/profile` and mention
  `database/queries.py` and the `tests/` folder.

## Files to create
- `database/queries.py`
- `tests/conftest.py`
- `tests/test_queries.py`
- `tests/test_profile.py`

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs — raw `sqlite3` via `get_db()` only
- Parameterised queries only — never string-format SQL
- Every query must filter by `user_id` — a user must never see another user's expenses
- Passwords hashed with werkzeug (no changes to auth in this step)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- No inline styles
- Keep the authentication guard: check `session.get("user_id")`; if absent, `redirect(url_for("login"))`
- Formatting is done in Python, not in SQL:
  - Amounts: `₹` + thousands separator + two decimals, e.g. `₹1,850.00`
  - Dates: day without leading zero, e.g. `5 Dec 2026`
- Stat tiles keep the same three labels: "Total spent", "Transactions", "Top category"
- A user with no expenses must get `₹0.00`, `0`, and "—" as top category — no errors, no division by zero
- Tests must never touch the real `expense_tracker.db`; `conftest.py` points `database.db.DB_PATH` at a temporary file before creating the tables

## Subagent split
While implementing, split the work across three parallel subagents:
- Subagent 1 — summary stats: `get_summary_stats()` and its tests
- Subagent 2 — transaction history: `get_recent_transactions()` and its tests
- Subagent 3 — category breakdown: `get_category_breakdown()` and its tests

The main agent writes `get_user_by_id()`, wires all helpers into `profile()`
in `app.py`, and writes the route tests after the three subagents finish.

## Tests to write

### Unit tests (`tests/test_queries.py`)
- `get_summary_stats` returns total 5149.0, count 8 and top category "Bills" for the seed user
- `get_summary_stats` returns zeros and `None` for a user with no expenses
- `get_recent_transactions` returns 8 rows for the seed user, newest date first
- `get_recent_transactions` only returns rows that belong to the given user
- `get_category_breakdown` returns 7 categories ordered by total descending
- `get_category_breakdown` percentages add up to 100
- `get_category_breakdown` returns an empty list for a user with no expenses
- `get_user_by_id` returns initials "DU" for "Demo User" and `None` for an unknown id

### Route tests (`tests/test_profile.py`)
- `GET /profile` without login redirects to `/login`
- `GET /profile` while logged in returns HTTP 200
- The page shows the logged-in user's own name and email
- The page shows the correct total, transaction count and top category
- The transaction table shows 8 rows for the seed user
- The category breakdown shows 7 categories
- A brand-new user sees `₹0.00`, `0` transactions and no breakdown rows
- A second user never sees the seed user's expenses

## Definition of done
- [ ] Logging in as the seed user (demo@spendly.com / demo123) shows "Demo User" and "demo@spendly.com" on the profile page — not the hardcoded strings
- [ ] Total spent displayed on the profile page equals ₹5,149.00
- [ ] Transaction count displayed is 8
- [ ] Top category displayed is "Bills"
- [ ] Transaction list shows 8 rows ordered newest date first
- [ ] Category breakdown shows 7 categories with percentages that add up to 100 %
- [ ] All amounts on the page display the ₹ symbol
- [ ] Registering a brand-new user and visiting `/profile` shows ₹0.00 total spent, 0 transactions, and an empty category breakdown — no errors
- [ ] No hardcoded sample data remains in `profile()` in `app.py`
- [ ] All tests pass: `pytest tests/ -v`