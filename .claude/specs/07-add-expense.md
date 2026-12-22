# Spec: Add Expense

## Overview
Step 7 lets a signed-in user record a new expense. Until now the only expenses
in the database are the eight rows `seed_db()` gives the demo user, so a newly
registered user has an empty profile and no way to fill it. This step replaces
the placeholder at `/expenses/add` with a real form (amount, category, date and
an optional description) that validates the input, inserts one row into
`expenses` for the signed-in user, and returns to `/profile` with a
confirmation message. It is the first step that writes expense data from the
app; it comes now because the profile page already reads live data (Step 5)
and can be filtered by date (Step 6), so a new expense shows up there
immediately. Editing and deleting expenses follow in Steps 8 and 9.

## Depends on
- Step 1: Database setup (the `expenses` table, `get_db()` and `CATEGORIES`)
- Step 3: Login / Logout (`session["user_id"]` identifies the user)
- Step 4: Profile page design (the page the user returns to)
- Step 5: Backend routes for profile page (`/profile` shows the new row and
  `get_user_by_id()` confirms the session's user still exists)

## Routes
No new URLs. The existing placeholder route keeps its name (`add_expense`) and
its path, and gains the POST method:
- `GET /expenses/add` — show the add-expense form — logged-in only (redirect
  to `/login` if not authenticated)
- `POST /expenses/add` — validate the form, save the expense for the signed-in
  user and redirect to `/profile` — logged-in only (redirect to `/login` if
  not authenticated)

## Database changes
No database changes. The `expenses` table already has every column needed:
`user_id`, `amount` (REAL), `category`, `date` (TEXT, `YYYY-MM-DD`) and
`description` (nullable). `created_at` is filled in by its default.

## Database helper to add
In `database/db.py`, next to `create_user()`:

- `create_expense(user_id, amount, category, date, description=None)` —
  inserts one row into `expenses` with a parameterised `INSERT`, commits, and
  returns the new row's id. It opens the connection with `get_db()` and closes
  it in `finally`, like `create_user()`. It does no validation of its own;
  the view validates first.

`database/queries.py` stays read-only and is not changed.

## Templates
- **Create:** `templates/add_expense.html`
  - Extends `base.html`; title "Add expense — Spendly".
  - A heading "Add expense" and a single card holding
    `<form method="post" action="{{ url_for('add_expense') }}">`.
  - Fields, each with a visible `<label>`:
    - `amount` — `<input type="number" step="0.01" min="0.01" inputmode="decimal" required>`, labelled "Amount (₹)"
    - `category` — `<select required>` with one `<option>` per entry of
      `CATEGORIES`, in that order, after an empty "Choose a category" option
    - `date` — `<input type="date" required>`, pre-filled with today's date
      and with `max` set to today
    - `description` — `<input type="text" maxlength="200">`, labelled
      "Description (optional)"
  - An "Add expense" submit button and a "Cancel" link to `url_for('profile')`.
  - When validation fails, the error is shown above the form
    (`role="alert"`) and every field keeps what the user typed.
- **Modify:** `templates/profile.html`
  - Add an "Add expense" link to `url_for('add_expense')` in the page header,
    beside the title.
  - Show flashed messages (`get_flashed_messages(with_categories=true)`) below
    the header, so the "Expense added." confirmation is visible.
  - In the "No expenses yet." empty state (not the "in this period" one), add
    a link to the add-expense form.

## Files to change
- `app.py` — replace the `add_expense()` placeholder with the GET/POST view,
  add a `validate_expense()` helper beside `validate_registration()`, import
  `create_expense` and `CATEGORIES` from `database.db`, and move the route out
  of the "Placeholder routes" section.
- `database/db.py` — add `create_expense()`.
- `templates/profile.html` — the "Add expense" link, the flash messages and
  the empty-state link.
- `static/css/style.css` — a new "Add expense page" section whose rules all
  use the `expense-` prefix (for example `expense-section`, `expense-card`,
  `expense-form-actions`), plus `profile-`-prefixed rules in the existing
  "Profile page" section for the header link and the flash message. The
  form fields reuse the existing `form-group`, `form-input` and `btn-submit`
  classes.
- `tests/test_profile.py` — the profile page shows the "Add expense" link.
- `CLAUDE.md` — describe `/expenses/add` as complete (Step 7), mention
  `create_expense()`, `validate_expense()`, the new template and test files.

## Files to create
- `templates/add_expense.html`
- `tests/test_add_expense.py` — route tests for `/expenses/add`
- `tests/test_db.py` — unit tests for `create_expense()`

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs — raw `sqlite3` via `get_db()` only
- Parameterised queries only — never string-format a value into SQL
- Passwords hashed with werkzeug (no changes to auth in this step)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- No inline styles and no new JavaScript; the form is a plain POST form
- Keep the authentication guard as it is on both methods:
  `session.get("user_id")`, else `redirect(url_for("login"))`. No
  `login_required` decorator.
- The expense always belongs to `session["user_id"]`. The form has no
  `user_id` field, and a `user_id` sent in the POST body is ignored.
- If the session's user no longer exists (`get_user_by_id()` returns `None`),
  clear the session and redirect to `/login`, as `/profile` does, instead of
  letting the foreign key raise an error.
- Validate in `app.py` with `validate_expense(amount, category, date, description)`,
  which returns `(cleaned, error)`: a dict of values ready to save and `None`,
  or `None` and the first error message. Check in this order:
  - Amount, category or date empty: "Please fill in the amount, category and date."
  - Amount is not a number, is not finite (`nan`, `inf`), or is zero or
    negative: "Please enter an amount greater than zero."
  - Amount has more than two decimal places: "Amounts can have at most two decimal places."
  - Amount above 10,000,000: "That amount is too large."
  - Category not in `CATEGORIES` (exact match): "Please choose a category from the list."
  - Date that `date.fromisoformat()` rejects: "Please enter a valid date."
  - Date after today: "The date cannot be in the future."
  - Description longer than 200 characters: "Descriptions can be at most 200 characters."
- Parse the amount with `decimal.Decimal` so the finite and two-decimal checks
  are exact, then store it as a float.
- Strip whitespace from every field. An empty description is stored as `NULL`,
  not as an empty string, so the profile page shows "—" for it.
- The date is stored as `YYYY-MM-DD` text, re-formatted from the parsed date.
- On a validation error, re-render the form with HTTP 200, the error message
  and the typed values; nothing is written to the database.
- On success, `flash("Expense added.", "success")` and redirect to
  `url_for("profile")` (Post/Redirect/Get, so a reload does not add the
  expense twice).
- The category list comes from `CATEGORIES` in `database/db.py`; do not
  repeat the names in the template or the view.
- Amounts are in rupees; the form shows ₹ and no other currency.
- CSRF protection is out of scope for this step (no form in the app has it
  yet); do not add a dependency for it.
- Tests never touch the real `expense_tracker.db` (use the existing
  `conftest.py` fixtures)

## Tests to write

### Unit tests (`tests/test_db.py`)
- `create_expense()` returns the new id and the row holds the given user id,
  amount, category, date and description
- `create_expense()` without a description stores `NULL`
- `create_expense()` for one user does not change another user's rows
- A new expense is counted by `get_summary_stats()` and listed by
  `get_recent_transactions()` for that user

### Route tests (`tests/test_add_expense.py`)
- `GET /expenses/add` without login redirects to `/login`
- `POST /expenses/add` without login redirects to `/login` and adds no row
- `GET /expenses/add` while logged in returns 200 and shows the four fields,
  all seven categories and today's date in the date field
- A valid POST redirects to `/profile`, and the profile page then shows
  "Expense added." and the new expense
- For the seed user, adding ₹250.50 of Food dated today changes the total to
  ₹5,399.50 and the transaction count to 9
- A valid POST with no description saves the row and the profile shows "—"
- The expense is saved for the logged-in user even when the POST body
  carries another `user_id`
- Each validation error above returns 200, shows its message, keeps the typed
  values and adds no row: missing fields, `abc`, `0`, `-5`, `nan`, `inf`,
  `10.999`, `10000001`, a category not in the list, `not-a-date`, tomorrow's
  date, a 201-character description
- A description containing HTML (`<script>`) is shown escaped on the profile
  page
- A session whose user was deleted is cleared and redirected to `/login`

### Route test (`tests/test_profile.py`)
- The profile page links to `/expenses/add`

## Definition of done
- [ ] Signed out, visiting `/expenses/add` redirects to `/login`
- [ ] Signed in as demo@spendly.com / demo123, the profile page shows an "Add expense" link that opens `/expenses/add`
- [ ] The form shows Amount (₹), Category, Date and Description (optional), with the seven categories in the list and today's date pre-filled
- [ ] Submitting ₹250.50, Food, today's date and "Lunch at office" returns to `/profile` with the message "Expense added."
- [ ] The profile then shows total ₹5,399.50, 9 transactions, and "Lunch at office" at the top of the transaction history with a Food badge
- [ ] Reloading the profile page after adding does not add the expense again, and the message is gone
- [ ] Adding an expense with no description shows "—" in the description column
- [ ] Submitting an amount of 0, a negative amount or text shows "Please enter an amount greater than zero." and saves nothing
- [ ] Submitting a date after today shows "The date cannot be in the future." and saves nothing
- [ ] After a validation error the form still holds the values that were typed
- [ ] A newly registered user sees a link to the form in the "No expenses yet." message, and their first expense appears on their own profile only
- [ ] An expense added by one user never appears on another user's profile
- [ ] "Cancel" returns to `/profile` without saving
- [ ] `/expenses/<id>/edit` and `/expenses/<id>/delete` still return their placeholder text
- [ ] All tests pass: `pytest tests/ -v`
