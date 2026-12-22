# Spec: Edit Expense

## Overview
Step 8 lets a signed-in user correct an expense they have already recorded.
Since Step 7 a user can add expenses, but a typo in the amount or a wrong
category stays in their totals for good. This step replaces the placeholder at
`/expenses/<id>/edit` with a real form, pre-filled with the expense's current
amount, category, date and description. Saving it validates the input with the
same rules as the add-expense form, updates that one row, and returns to
`/profile` with a confirmation message. Each row of the profile page's
transaction history gains an "Edit" link that opens the form. It is the first
step where a URL carries an expense id, so it is also the first step that must
check the expense belongs to the signed-in user. Deleting an expense follows
in Step 9.

## Depends on
- Step 1: Database setup (the `expenses` table, `get_db()` and `CATEGORIES`)
- Step 3: Login / Logout (`session["user_id"]` identifies the user)
- Step 5: Backend routes for profile page (`get_recent_transactions()` feeds
  the table that gets the "Edit" links)
- Step 7: Add expense (`validate_expense()`, `get_session_user()`, the form
  markup and the `expense-` styles, all reused here)

## Routes
No new URLs. The existing placeholder route keeps its name (`edit_expense`),
its path and its `id` argument, and gains the POST method:
- `GET /expenses/<int:id>/edit` — show the edit form, pre-filled with the
  expense — logged-in only (redirect to `/login` if not authenticated); 404 if
  the expense does not exist or belongs to another user
- `POST /expenses/<int:id>/edit` — validate the form, update the expense and
  redirect to `/profile` — logged-in only (redirect to `/login` if not
  authenticated); 404 if the expense does not exist or belongs to another user

## Database changes
No database changes. The `expenses` table already has every column needed.
`id`, `user_id` and `created_at` are never changed by an edit.

## Database helpers to add or change
- `database/db.py`, next to `create_expense()`:
  `update_expense(expense_id, user_id, amount, category, date, description=None)`
  — runs one parameterised
  `UPDATE expenses SET amount = ?, category = ?, date = ?, description = ? WHERE id = ? AND user_id = ?`,
  commits, and returns `True` when a row was updated (`cursor.rowcount == 1`)
  and `False` otherwise. It opens the connection with `get_db()` and closes it
  in `finally`. It does no validation of its own; the view validates first.
- `database/queries.py`:
  - Add `get_expense_by_id(expense_id, user_id)` — returns
    `{"id", "amount", "category", "date", "description"}` for that expense, or
    `None` when no row has that id **and** that `user_id`. Values are raw (a
    float, an ISO date string, `None` for a missing description).
  - `get_recent_transactions()` also selects `id` and includes it in each
    dict, so the profile page can build the edit links. Nothing else about it
    changes.

## Templates
- **Create:** `templates/_expense_fields.html`
  - A partial (it does not extend `base.html`; it is only ever included) that
    holds the four `form-group` blocks now in `add_expense.html`: amount,
    category, date and description, unchanged. It reads `form`, `categories`,
    `today` and `max_description` from the including template's context.
- **Create:** `templates/edit_expense.html`
  - Extends `base.html`; title "Edit expense — Spendly".
  - Same layout and classes as `add_expense.html`: a heading "Edit expense",
    the subtitle "Change the details and save.", and one `expense-card`
    holding `<form method="post" action="{{ url_for('edit_expense', id=expense_id) }}">`.
  - The error message above the form (`role="alert"`), then
    `{% include "_expense_fields.html" %}`.
  - A "Save changes" submit button and a "Cancel" link to `url_for('profile')`.
- **Modify:** `templates/add_expense.html`
  - Replace its four field blocks with `{% include "_expense_fields.html" %}`.
    The rendered page must not change.
- **Modify:** `templates/profile.html`
  - Add a last column to the transaction table, with a visually hidden header
    "Actions". Each row holds
    `<a class="profile-edit-link" href="{{ url_for('edit_expense', id=tx.id) }}">Edit</a>`
    with an `aria-label` that names the expense, for example
    "Edit Electricity bill" (or "Edit expense" when it has no description).

## Files to change
- `app.py` — replace the `edit_expense()` placeholder with the GET/POST view
  and move it out of the "Placeholder routes" section, next to
  `add_expense()`; let `render_expense_form()` take the template name (and the
  expense id for the edit form) so both views share it; add `id` to the
  transaction dicts built in `profile()`; import `update_expense` and
  `get_expense_by_id`, and `abort` from Flask.
- `database/db.py` — add `update_expense()`.
- `database/queries.py` — add `get_expense_by_id()`; add `id` to
  `get_recent_transactions()`.
- `templates/add_expense.html` — include the shared fields partial.
- `templates/profile.html` — the "Actions" column with the "Edit" links.
- `static/css/style.css` — in the existing "Profile page" section, rules for
  `profile-col-actions` and `profile-edit-link` (and a `profile-`-prefixed
  visually-hidden rule for the column header if no such utility exists). The
  edit page needs no new rules: it reuses the `expense-` classes.
- `tests/test_db.py` — unit tests for `update_expense()`.
- `tests/test_queries.py` — tests for `get_expense_by_id()` and the `id` key
  in `get_recent_transactions()`.
- `tests/test_profile.py` — the transaction rows link to their edit pages.
- `CLAUDE.md` — describe `/expenses/<id>/edit` as complete (Step 8), mention
  `update_expense()`, `get_expense_by_id()`, the new templates and the new
  test file; only `/expenses/<id>/delete` remains a placeholder.

## Files to create
- `templates/_expense_fields.html`
- `templates/edit_expense.html`
- `tests/test_edit_expense.py` — route tests for `/expenses/<id>/edit`

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs — raw `sqlite3` via `get_db()` only
- Parameterised queries only — never string-format a value into SQL
- Passwords hashed with werkzeug (no changes to auth in this step)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html` (the `_expense_fields.html` partial is
  included by pages that do, and is never rendered on its own)
- No inline styles and no new JavaScript; the form is a plain POST form
- Keep the authentication guard as it is on both methods:
  `session.get("user_id")`, else `redirect(url_for("login"))`, then
  `get_session_user()`, else `redirect(url_for("login"))`. No `login_required`
  decorator. The guard runs before the expense is looked up, so a signed-out
  visitor is redirected for every id, existing or not.
- Ownership is checked in SQL, never in the template or by comparing ids in
  the view alone: both `get_expense_by_id()` and `update_expense()` filter by
  `id = ? AND user_id = ?` with `session["user_id"]`.
- An expense that does not exist and an expense that belongs to another user
  give the same response, `abort(404)`, on GET and on POST, so the app does
  not reveal which ids exist. Nothing is written in either case.
- If `update_expense()` returns `False` (the row was removed between loading
  and saving), respond with 404 instead of flashing success.
- The form has no `id` or `user_id` field. The expense id comes only from the
  URL, the owner only from the session; an `id` or `user_id` in the POST body
  is ignored. An edit never moves an expense to another user.
- Validate with the existing `validate_expense()` — same rules, same order and
  same messages as Step 7. Do not copy or fork it.
- On GET, pre-fill the form from the stored row: the amount formatted with two
  decimals and no thousands separator (`450.0` → `450.00`), the category
  selected, the date as `YYYY-MM-DD`, and an empty string for a `NULL`
  description.
- The date field's `max` is today, as on the add form. An expense whose stored
  date is in the future (the seed data can hold one, because `seed_db()` dates
  rows up to the 25th of the current month) still opens in the form with its
  date shown; saving it requires a date that is not in the future.
- On a validation error, re-render the edit form with HTTP 200, the error
  message and the typed values (not the stored ones); nothing is written.
- On success, `flash("Expense updated.", "success")` and redirect to
  `url_for("profile")` (Post/Redirect/Get). Saving the form without changing
  anything is a success too.
- Clearing the description stores `NULL`, so the profile page shows "—".
- The redirect goes to the unfiltered profile page; carrying the date filter
  through the edit is out of scope.
- The add-expense page must behave exactly as before: its tests in
  `tests/test_add_expense.py` pass unchanged.
- `/expenses/<id>/delete` stays a placeholder; no delete link is added yet.
- CSRF protection is still out of scope (no form in the app has it yet); do
  not add a dependency for it.
- Tests never touch the real `expense_tracker.db` (use the existing
  `conftest.py` fixtures). Tests that post a date send one explicitly (today
  or earlier) instead of relying on a seed row's date.

## Tests to write

### Unit tests (`tests/test_db.py`)
- `update_expense()` returns `True` and the row holds the new amount,
  category, date and description, with `id`, `user_id` and `created_at`
  unchanged
- `update_expense()` without a description stores `NULL`
- `update_expense()` with another user's id returns `False` and leaves the
  row unchanged
- `update_expense()` with an id that does not exist returns `False`
- Updating one expense leaves every other row unchanged

### Query tests (`tests/test_queries.py`)
- `get_expense_by_id()` returns the five keys with raw values for the owner
- `get_expense_by_id()` returns `None` for another user's expense and for an
  id that does not exist
- Each dict from `get_recent_transactions()` has an `id` that matches its row

### Route tests (`tests/test_edit_expense.py`)
- `GET` and `POST /expenses/<id>/edit` without login redirect to `/login`,
  and the POST changes nothing
- `GET` while logged in returns 200 and shows the expense's amount (two
  decimals), its category selected, its date and its description
- `GET` for an expense with no description shows an empty description field
- A valid POST redirects to `/profile`, and the profile page then shows
  "Expense updated." and the new values
- For the seed user, changing "Electricity bill" from ₹1,850.00 to ₹2,000.00
  changes the total to ₹5,299.00 and leaves the transaction count at 8
- A valid POST with an empty description stores `NULL` and the profile shows
  "—"
- Posting the form unchanged succeeds and leaves the row as it was
- `GET` and `POST` for another user's expense return 404 and change nothing
- `GET` and `POST` for an id that does not exist return 404
- A `user_id` or `id` in the POST body is ignored: the expense in the URL is
  updated and stays with its owner
- Each validation error returns 200, shows its message, keeps the typed
  values and leaves the row unchanged: missing fields, `abc`, `0`, `-5`,
  `nan`, `inf`, `10.999`, `10000001`, a category not in the list,
  `not-a-date`, tomorrow's date, a 201-character description
- A description containing HTML (`<script>`) is shown escaped in the edit
  form and on the profile page
- A session whose user was deleted is cleared and redirected to `/login`

### Route tests (`tests/test_profile.py`)
- Each transaction row links to `/expenses/<its id>/edit`
- A user with no expenses sees no edit links

## Definition of done
- [ ] Signed out, visiting `/expenses/1/edit` redirects to `/login`
- [ ] Signed in as demo@spendly.com / demo123, every row of the transaction history has an "Edit" link
- [ ] Clicking "Edit" on "Electricity bill" opens a form titled "Edit expense" showing 1850.00, Bills, its date and "Electricity bill"
- [ ] Changing the amount to 2000 and saving returns to `/profile` with the message "Expense updated."
- [ ] The profile then shows total ₹5,299.00, still 8 transactions, and "Electricity bill" at ₹2,000.00
- [ ] Reloading the profile page does not repeat the message
- [ ] Changing the category to Food and saving moves the amount from Bills to Food in the category breakdown
- [ ] Clearing the description and saving shows "—" in the description column
- [ ] Submitting an amount of 0, a negative amount or text shows "Please enter an amount greater than zero." and changes nothing
- [ ] Submitting a date after today shows "The date cannot be in the future." and changes nothing
- [ ] After a validation error the form still holds the values that were typed
- [ ] "Cancel" returns to `/profile` without saving
- [ ] Visiting `/expenses/99999/edit` shows a 404 page
- [ ] Signed in as a second user, visiting the edit URL of a demo-user expense shows the same 404 page, and that expense is unchanged
- [ ] `/expenses/add` looks and works exactly as before
- [ ] `/expenses/<id>/delete` still returns its placeholder text
- [ ] All tests pass: `pytest tests/ -v`
