# Spec: Date Filter

## Overview
Step 6 adds a date-range filter to the profile page. Until now `/profile`
always summarises every expense the user has ever recorded. This step lets the
signed-in user pick a "from" date, a "to" date, or both, and the three stat
tiles, the transaction history and the category breakdown all narrow to the
expenses inside that range. The filter travels in the query string
(`/profile?date_from=2026-12-05&date_to=2026-12-16`), so a filtered view can be
bookmarked and reloaded, and nothing is stored on the server. It comes at this
point in the roadmap because the profile page now shows live data (Step 5) and
the read-only queries are in place; adding, editing and deleting expenses
follow in Steps 7 to 9.

## Depends on
- Step 1: Database setup (`expenses.date` is stored as `YYYY-MM-DD` text)
- Step 3: Login / Logout (`session["user_id"]` identifies the user)
- Step 4: Profile page design (the page layout and `profile-` styles)
- Step 5: Backend routes for profile page (`database/queries.py` and the live `/profile` view)

## Routes
No new routes. The existing route gains two optional query parameters:
- `GET /profile?date_from=YYYY-MM-DD&date_to=YYYY-MM-DD` — render the profile
  page for expenses dated within the range, both ends inclusive — logged-in
  only (redirect to `/login` if not authenticated)

Either parameter may be left out or empty. With neither, the page behaves
exactly as it does today (all time).

## Database changes
No database changes. `expenses.date` already holds ISO `YYYY-MM-DD` strings,
which compare correctly as text.

## Query helpers to change
In `database/queries.py`, give these three functions two optional keyword
arguments, `date_from=None` and `date_to=None` (ISO date strings):

- `get_summary_stats(user_id, date_from=None, date_to=None)`
- `get_recent_transactions(user_id, limit=10, date_from=None, date_to=None)`
- `get_category_breakdown(user_id, date_from=None, date_to=None)`

When `date_from` is given, add `AND date >= ?`; when `date_to` is given, add
`AND date <= ?`. Both ends are inclusive. With both left as `None` the
functions return exactly what they return today, so the existing calls and
tests keep working unchanged. Build the WHERE clause once in a small private
helper (for example `_date_clause(date_from, date_to)` returning the SQL
fragment and its parameters) so the three functions share it. The fragment is
made only of fixed strings; the dates always go in as `?` parameters.

`get_user_by_id()` is not filtered.

## Templates
- **Create:** none
- **Modify:** `templates/profile.html`
  - Add a filter form between the user card and the stat tiles:
    `<form method="get" action="{{ url_for('profile') }}">` with two
    `<input type="date">` fields named `date_from` and `date_to` (each with a
    visible `<label>`), an "Apply" submit button, and a "Clear" link to
    `url_for('profile')` that is shown only when a filter is active.
  - Pre-fill both inputs with the values currently applied.
  - Show the validation error above the form when there is one.
  - When a filter is active and nothing matches, the empty-state messages read
    "No expenses in this period." and "Nothing to break down in this period."
    instead of the "yet" wording.

## Files to change
- `app.py` — in `profile()`, read `date_from` and `date_to` from
  `request.args`, validate them with a new helper, pass them to the three
  query functions, and pass the applied values, the period label and any
  error to the template.
- `database/queries.py` — the optional date arguments described above.
- `templates/profile.html` — the filter form and the period-aware empty states.
- `static/css/style.css` — rules for the filter form, in the existing
  "Profile page" section, all with the `profile-` prefix (for example
  `profile-filter`, `profile-filter-field`, `profile-filter-actions`).
- `tests/test_queries.py` — date-range tests for the three query functions.
- `tests/test_profile.py` — route tests for the filter.
- `CLAUDE.md` — describe the filter on `/profile` and the new query arguments.

## Files to create
No new files.

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs — raw `sqlite3` via `get_db()` only
- Parameterised queries only — never string-format a value into SQL
- Passwords hashed with werkzeug (no changes to auth in this step)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- No inline styles and no new JavaScript; the form is a plain GET form
- Every query still filters by `user_id` — the date filter narrows a user's
  own rows and never widens them
- Keep the authentication guard as it is: `session.get("user_id")`, else
  `redirect(url_for("login"))`
- Validate in `app.py` with a helper, `parse_date_filter(date_from, date_to)`,
  that returns the two cleaned values and an error message (or `None`):
  - An empty or missing value means "no bound on that side"
  - A value that `date.fromisoformat()` rejects gives the error
    "Please enter valid dates."
  - `date_from` later than `date_to` gives the error
    "The start date must be on or before the end date."
  - When there is an error, the page still returns HTTP 200, shows the error,
    keeps what the user typed in the inputs where it is a valid date, and
    shows the unfiltered (all-time) data
- The note under "Total spent" names the period:
  - no filter: "All time"
  - both dates: "5 Dec 2026 – 16 Dec 2026"
  - only a start date: "From 5 Dec 2026"
  - only an end date: "Up to 16 Dec 2026"
  Dates use the existing `format_date()`.
- The transaction history keeps its limit of 10 rows, newest first, within the
  range
- Category percentages still add up to exactly 100 within the range
- A range with no expenses shows ₹0.00, 0 and "—", with no errors and no
  division by zero
- Formatting stays in Python; the query functions keep returning raw values
- Tests never touch the real `expense_tracker.db` (use the existing
  `conftest.py` fixtures)

## Tests to write
The seed user's eight expenses are dated on days 1, 3, 5, 8, 12, 16, 20 and 25
of the current month. Build the test dates the same way `seed_db()` does
(`date.today().replace(day=N).isoformat()`).

### Unit tests (`tests/test_queries.py`)
- `get_summary_stats` for day 5 to day 16 returns total 4099.0, count 4,
  4 categories and top category "Bills"
- `get_summary_stats` with only `date_from` = day 16 returns total 1779.0 and
  count 3
- `get_summary_stats` with only `date_to` = day 3 returns total 570.0 and
  count 2
- Both ends are inclusive: day 5 to day 5 returns exactly one expense (1850.0)
- `get_recent_transactions` for day 5 to day 16 returns 4 rows, newest first,
  all inside the range
- `get_category_breakdown` for day 5 to day 16 returns 4 categories whose
  percentages add up to 100
- A range with no expenses (for example a year ago) returns zeros, `None`
  and empty lists
- A date range never returns another user's rows
- Calling each function without the date arguments returns the same result as
  before

### Route tests (`tests/test_profile.py`)
- `GET /profile?date_from=…&date_to=…` without login redirects to `/login`
- A valid range returns 200 and shows ₹4,099.00, 4 transactions and "Bills"
- Both inputs are pre-filled with the applied dates
- The "Clear" link appears only when a filter is active
- A range with no expenses shows ₹0.00, 0 and "No expenses in this period."
- `date_from=not-a-date` returns 200, shows "Please enter valid dates." and
  the all-time total ₹5,149.00
- `date_from` later than `date_to` returns 200, shows the start/end error and
  the all-time total
- Empty parameters (`?date_from=&date_to=`) behave like no filter

## Definition of done
- [ ] Signed in as demo@spendly.com / demo123, `/profile` with no query string looks and behaves as before: ₹5,149.00, 8 transactions, top category "Bills", note "All time"
- [ ] The profile page shows a "From" date field, a "To" date field and an "Apply" button
- [ ] Choosing the 5th to the 16th of the current month and pressing Apply shows ₹4,099.00, 4 transactions, top category "Bills", 4 rows in the table and 4 categories in the breakdown
- [ ] The URL after applying contains `date_from` and `date_to`, and reloading it shows the same filtered view
- [ ] The note under "Total spent" names the chosen period
- [ ] Setting only a start date, or only an end date, filters on that side alone
- [ ] Expenses dated exactly on the start or end date are included
- [ ] The category percentages add up to 100 % in a filtered view
- [ ] A range with no expenses shows ₹0.00, 0, "—" and the "in this period" empty messages, with no error page
- [ ] A start date after the end date shows "The start date must be on or before the end date." and the unfiltered data
- [ ] Editing the URL to `date_from=abc` shows "Please enter valid dates." and does not crash
- [ ] "Clear" returns to `/profile` with no query string and is hidden when no filter is active
- [ ] Visiting a filtered URL while signed out redirects to `/login`
- [ ] All tests pass: `pytest tests/ -v`
