# Plan: Step 8 — Edit Expense

Implements `.claude/specs/08-edit-expense.md` on branch `feature/edit-expense`.

## 1. Database layer
- `database/db.py`: add `update_expense(expense_id, user_id, amount, category, date, description=None)` after `create_expense()`. One parameterised `UPDATE ... WHERE id = ? AND user_id = ?`, commit, return `cursor.rowcount == 1`, close in `finally`.
- `database/queries.py`: add `get_expense_by_id(expense_id, user_id)`, filtered by both ids, returning `{"id", "amount", "category", "date", "description"}` or `None`.
- `database/queries.py`: `get_recent_transactions()` also selects `id` and puts it in each dict.

## 2. Templates
- Create `templates/_expense_fields.html`: move the four `form-group` blocks out of `add_expense.html` unchanged.
- `templates/add_expense.html`: replace those blocks with `{% include "_expense_fields.html" %}`; the rendered HTML stays the same.
- Create `templates/edit_expense.html`: same layout and `expense-` classes, heading "Edit expense", subtitle "Change the details and save.", form posting to `url_for('edit_expense', id=expense_id)`, error with `role="alert"`, the include, "Save changes" and a "Cancel" link to the profile.
- `templates/profile.html`: add a last "Actions" column (visually hidden header) with an "Edit" link per row, `aria-label` "Edit <description>" or "Edit expense".

## 3. `app.py`
- Import `update_expense`, `get_expense_by_id` and Flask's `abort`.
- `render_expense_form(form, error=None, template="add_expense.html", expense_id=None)`: both views share it; the add view's calls stay as they are.
- `profile()`: add `"id": tx["id"]` to each transaction dict, and keep the raw description available for the `aria-label` (`None` when missing).
- Replace the `edit_expense(id)` placeholder with a GET/POST view placed after `add_expense()`:
  - Guard first: `session.get("user_id")` check, then `get_session_user()`, both redirecting to `/login`.
  - `get_expense_by_id(id, session["user_id"])`; `abort(404)` when `None` (same for missing and other users' rows).
  - GET: pre-fill with amount as `f"{amount:.2f}"`, category, date, and `""` for a `NULL` description.
  - POST: read the four fields as the add view does, run `validate_expense()`; on error re-render with HTTP 200 and the typed values.
  - On success call `update_expense()`; `abort(404)` if it returns `False`, else `flash("Expense updated.", "success")` and redirect to `/profile`.
- Only `delete_expense` stays in the "Placeholder routes" section.

## 4. CSS (`static/css/style.css`, "Profile page" section)
- Add `profile-col-actions`, `profile-edit-link` (hover and `focus-visible` states, CSS variables only) and `profile-visually-hidden`, since the stylesheet has no such utility yet.
- No new rules for the edit page.

## 5. Tests
- Delegate to `spendly-test-writer` so the tests are written from the spec: new `tests/test_edit_expense.py`, plus additions to `test_db.py`, `test_queries.py` and `test_profile.py` as the spec lists.
- Run the whole suite with `spendly-test-runner`; `tests/test_add_expense.py` must pass unchanged.

## 6. Manual check and docs
- Start the dev server and walk through the spec's "Definition of done" as the demo user and as a second user (404 on the demo user's expense).
- Update `CLAUDE.md`: `/expenses/<id>/edit` complete (Step 8), the new helpers, templates and test file; only delete remains a placeholder.

## Not in this plan
- No commit or push unless asked.
- No delete link, no CSRF token, no carrying the date filter through the edit (all out of scope in the spec).
