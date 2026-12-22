# Plan: Step 9 — Delete Expense

Implements `.claude/specs/09-delete-expense.md` on branch `feature/delete-expense`.
All paths are inside `expense-tracker/`.

## Approach
- `GET /expenses/<id>/delete` shows a confirmation page and changes nothing.
- `POST /expenses/<id>/delete` removes the row, then redirects to `/profile`.
- Ownership is enforced in SQL (`id = ? AND user_id = ?`); missing and foreign ids both give 404.

## Steps
1. **`database/db.py`**: add `delete_expense(expense_id, user_id)` after `update_expense()`.
   One parameterised `DELETE`, commit, return `cursor.rowcount == 1`, close in `finally`.
2. **`app.py` imports**: import the helper as `delete_expense_row`, since the view keeps the name `delete_expense`.
3. **`app.py` view**: replace the placeholder with a GET/POST view placed after `edit_expense()`.
   - Same guard order as edit: `session.get("user_id")`, `get_session_user()`, then `id > MAX_SQLITE_INTEGER` gives 404.
   - GET: load with `get_expense_by_id()`, 404 if `None`, render `delete_expense.html` with values formatted by `format_date()` and `format_rupees()`, and "—" for no description.
   - POST: call `delete_expense_row(id, session["user_id"])`; 404 if it returns `False`; otherwise flash "Expense deleted." and redirect to `profile`.
   - Remove the empty "Placeholder routes" section header.
4. **`app.py` `profile()`**: add `delete_label` ("Delete <description>" or "Delete expense") to each transaction dict.
5. **`templates/delete_expense.html`** (new): extends `base.html`, heading "Delete expense", subtitle "This cannot be undone.", a `<dl class="expense-summary">` with Date, Description, Category and Amount, then a field-less POST form with a "Delete expense" button and a "Cancel" link.
6. **`templates/profile.html`**: add the "Delete" link after "Edit" in the Actions cell, with `aria-label="{{ tx.delete_label }}"`.
7. **`static/css/style.css`**:
   - Profile section: `profile-delete-link` in `var(--danger)`, with spacing from the Edit link.
   - Add expense section: `expense-summary` rules and `expense-delete-button` with a `var(--danger)` background.
   - No hex values and no inline styles.
8. **Tests**:
   - `tests/test_db.py`: five unit tests for `delete_expense()`.
   - `tests/test_delete_expense.py` (new): the route tests listed in the spec, using the `conftest.py` helpers.
   - `tests/test_profile.py`: replace `test_profile_has_no_delete_links_yet` with tests for the delete links and for no links on an empty profile.
   - `tests/test_add_expense.py`: remove `test_delete_still_returns_its_placeholder_text`.
9. **`CLAUDE.md`**: mark `/expenses/<id>/delete` complete (Step 9), mention `delete_expense()`, the new template and the new test file.

## Verification
- Run `pytest` from `expense-tracker/` with the repo-root venv; every test must pass.
- Run the app and walk the spec's "Definition of done" list as demo@spendly.com: total ₹5,149.00 becomes ₹3,299.00, 8 transactions become 7, top category becomes Shopping.
- Confirm a GET to the delete URL deletes nothing and a repeated POST gives 404.

## Out of scope
- CSRF tokens, undo, soft delete, bulk delete, a delete button on the edit page, and keeping the date filter across the redirect.
