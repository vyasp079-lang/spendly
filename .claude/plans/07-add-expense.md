# Plan: Step 7 — Add Expense

Implements `.claude/specs/07-add-expense.md` on branch `feature/add-expense`.
All paths are inside `expense-tracker/` unless they start with `.claude/` or `CLAUDE.md`.

## 0. Save the plan
- On approval, copy this plan to `.claude/plans/07-add-expense.md` (the location you asked for) before touching code.

## 1. Database helper — `database/db.py`
- Add `create_expense(user_id, amount, category, date, description=None)` right after `create_user()`.
- One parameterised `INSERT INTO expenses (user_id, amount, category, date, description)`, commit, return `cursor.lastrowid`, close in `finally`.
- No validation here; `database/queries.py` is untouched.

## 2. Validation helper — `app.py`
- Add `validate_expense(amount, category, date, description)` beside `validate_registration()`; returns `(cleaned, error)`.
- Strip every field, then check in the spec's order: missing fields → amount not a number / not finite / ≤ 0 → more than two decimals → above 10,000,000 → category not in `CATEGORIES` → invalid date → future date → description over 200 characters.
- Parse the amount with `decimal.Decimal` (catch `InvalidOperation`, use `is_finite()` and `as_tuple().exponent` for the decimals check), store as `float`.
- `cleaned` holds `amount` (float), `category`, `date` (re-formatted ISO text) and `description` (`None` when empty).
- New imports: `Decimal`, `InvalidOperation`, and `CATEGORIES`, `create_expense` from `database.db`.

## 3. Route — `app.py`
- Replace the placeholder with `@app.route("/expenses/add", methods=["GET", "POST"])`, keeping the function name `add_expense`; move it above the "Placeholder routes" section.
- Guard: no `session["user_id"]` → redirect to `login`. `get_user_by_id()` returns `None` → clear the session, redirect to `login`.
- GET: render `add_expense.html` with `categories=CATEGORIES`, `today=date.today().isoformat()` and the date pre-filled with today.
- POST: read the four fields from `request.form` (never `user_id`), validate; on error re-render with HTTP 200, the message and the typed values; on success call `create_expense(session["user_id"], ...)`, `flash("Expense added.", "success")`, redirect to `profile`.

## 4. Template — `templates/add_expense.html` (new)
- Extends `base.html`, title "Add expense — Spendly", heading "Add expense", one card with a POST form to `url_for('add_expense')`.
- Fields with visible labels: amount (`type="number" step="0.01" min="0.01" inputmode="decimal" required`), category `<select>` looped from `categories` after an empty "Choose a category" option, date (`type="date"`, `max` = today), description (`maxlength="200"`).
- Error shown above the form with `role="alert"`; every field re-filled, the chosen category kept `selected`.
- "Add expense" submit button and a "Cancel" link to `url_for('profile')`.

## 5. Profile page — `templates/profile.html`
- "Add expense" link in the header beside the title.
- Flashed messages (`get_flashed_messages(with_categories=true)`) below the header.
- A link to the form inside the "No expenses yet." empty state only, not the "in this period" one.

## 6. Styles — `static/css/style.css`
- New "Add expense page" section with `expense-` rules (`expense-section`, `expense-container`, `expense-card`, `expense-error`, `expense-form-actions`, `expense-cancel`); fields reuse `form-group`, `form-input`, `btn-submit`.
- Make sure `form-input` looks right on a `<select>`; add an `expense-`-scoped rule if it does not.
- In the "Profile page" section: `profile-header` laid out as a row, `profile-add-link`, `profile-flash`, `profile-empty-link`.
- CSS variables only, no hex values, no inline styles, no JavaScript.

## 7. Tests
- Delegate to the `spendly-test-writer` agent so the tests come from the spec, not the implementation.
- `tests/test_db.py` (new): `create_expense()` returns the id and stores the values; `NULL` description; other users' rows untouched; the new row shows in `get_summary_stats()` and `get_recent_transactions()`.
- `tests/test_add_expense.py` (new): login redirects on GET and POST; form contents; valid POST → redirect, "Expense added.", ₹5,399.50 and 9 transactions for the seed user; "—" for no description; a posted `user_id` is ignored; every validation error (200, message, values kept, no new row); escaped `<script>` description; deleted user's session cleared.
- `tests/test_profile.py`: the profile page links to `/expenses/add`.
- Run the whole suite with the `spendly-test-runner` agent; fix any failure in the code, not by loosening a test.

## 8. Manual check
- Start `python app.py`, sign in as demo@spendly.com / demo123 and walk through the spec's "Definition of done" list, including the reload-after-add check and a newly registered user.

## 9. Docs — `CLAUDE.md`
- Mark `/expenses/add` complete (Step 7); mention `create_expense()`, `validate_expense()`, `add_expense.html`, the `expense-` CSS prefix and the two new test files.

## Not in this step
- Edit and delete routes stay placeholders (Steps 8 and 9); no CSRF protection, no new dependencies, no database changes.
- No commit or push until you ask.
