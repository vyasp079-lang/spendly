# Spec: Delete Expense

## Overview
Step 9 lets a signed-in user remove an expense they recorded by mistake. Since
Step 8 a user can add and correct expenses, but a duplicate or a wrong entry
can only be edited, never removed, so it stays in their totals. This step
replaces the placeholder at `/expenses/<id>/delete` with a confirmation page
that shows the expense and asks the user to confirm; confirming deletes that
one row and returns to `/profile` with a confirmation message. Each row of the
profile page's transaction history gains a "Delete" link next to "Edit". A
delete cannot be undone, so it happens only on a POST and only after the
confirmation page, never from a plain link. This is the last placeholder
route: after this step a user can create, read, update and delete their own
expenses.

## Depends on
- Step 1: Database setup (the `expenses` table and `get_db()`)
- Step 3: Login / Logout (`session["user_id"]` identifies the user)
- Step 5: Backend routes for profile page (`get_recent_transactions()` feeds
  the table that gets the "Delete" links; `format_rupees()` and
  `format_date()` format the confirmation page's values)
- Step 7: Add expense (`get_session_user()` and the `expense-` styles)
- Step 8: Edit expense (`get_expense_by_id()`, the ownership and 404 rules,
  the `MAX_SQLITE_INTEGER` check and the "Actions" column, all reused here)

## Routes
No new URLs. The existing placeholder route keeps its name
(`delete_expense`), its path and its `id` argument, and gains the POST method:
- `GET /expenses/<int:id>/delete` — show the confirmation page for the
  expense; changes nothing — logged-in only (redirect to `/login` if not
  authenticated); 404 if the expense does not exist or belongs to another user
- `POST /expenses/<int:id>/delete` — delete the expense and redirect to
  `/profile` — logged-in only (redirect to `/login` if not authenticated); 404
  if the expense does not exist or belongs to another user

## Database changes
No database changes. No table, column or constraint is added. The delete is a
hard delete: the row is removed from `expenses`. No other table refers to
`expenses`, so nothing else needs to be cleaned up.

## Database helpers to add or change
- `database/db.py`, next to `update_expense()`:
  `delete_expense(expense_id, user_id)` — runs one parameterised
  `DELETE FROM expenses WHERE id = ? AND user_id = ?`, commits, and returns
  `True` when a row was deleted (`cursor.rowcount == 1`) and `False`
  otherwise. It opens the connection with `get_db()` and closes it in
  `finally`.
- `database/queries.py` — no changes. `get_expense_by_id()` already returns
  what the confirmation page needs.

Because the view in `app.py` is also named `delete_expense`, import the helper
under another name there, for example
`from database.db import delete_expense as delete_expense_row`. The view keeps
its name, because `url_for('delete_expense', ...)` depends on it.

## Templates
- **Create:** `templates/delete_expense.html`
  - Extends `base.html`; title "Delete expense — Spendly".
  - Same layout and classes as `edit_expense.html`: a heading "Delete
    expense", the subtitle "This cannot be undone.", and one `expense-card`.
  - Inside the card, a summary of the expense as a description list
    (`<dl class="expense-summary">`) with four rows: Date, Description,
    Category and Amount, formatted as on the profile page (`5 Dec 2026`, "—"
    for no description, `₹1,850.00`).
  - Then `<form method="post" action="{{ url_for('delete_expense', id=expense_id) }}">`
    with no input fields, holding a "Delete expense" submit button
    (`class="btn-submit expense-delete-button"`) and a "Cancel" link to
    `url_for('profile')` (`class="expense-cancel"`), inside
    `expense-form-actions`.
- **Modify:** `templates/profile.html`
  - In the "Actions" cell of each transaction row, after the "Edit" link, add
    `<a class="profile-delete-link" href="{{ url_for('delete_expense', id=tx.id) }}">Delete</a>`
    with an `aria-label` that names the expense, for example
    "Delete Electricity bill" (or "Delete expense" when it has no
    description). It is a link to the confirmation page, not a form.

## Files to change
- `app.py` — replace the `delete_expense()` placeholder with the GET/POST view
  and move it next to `edit_expense()`; remove the now-empty "Placeholder
  routes" section header; add `delete_label` to the transaction dicts built in
  `profile()`; import the `delete_expense` helper from `database.db` under
  another name.
- `database/db.py` — add `delete_expense()`.
- `templates/profile.html` — the "Delete" links.
- `static/css/style.css` — in the "Profile page" section, a
  `profile-delete-link` rule (like `profile-edit-link`, in `var(--danger)`)
  and spacing between the two links; in the "Add expense page" section,
  `expense-summary` rules and an `expense-delete-button` rule that gives the
  button a `var(--danger)` background.
- `tests/test_db.py` — unit tests for `delete_expense()`.
- `tests/test_profile.py` — the transaction rows link to their delete pages;
  replace `test_profile_has_no_delete_links_yet`, which asserts the opposite.
- `tests/test_add_expense.py` — remove
  `test_delete_still_returns_its_placeholder_text`, which no longer holds.
- `CLAUDE.md` — describe `/expenses/<id>/delete` as complete (Step 9), mention
  `delete_expense()`, the new template and the new test file; no placeholder
  routes remain.

## Files to create
- `templates/delete_expense.html`
- `tests/test_delete_expense.py` — route tests for `/expenses/<id>/delete`

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs — raw `sqlite3` via `get_db()` only
- Parameterised queries only — never string-format a value into SQL
- Passwords hashed with werkzeug (no changes to auth in this step)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- No inline styles and no new JavaScript: the confirmation is a server-rendered
  page, not a `confirm()` dialog
- **A GET never deletes.** `GET /expenses/<id>/delete` only renders the
  confirmation page. The row is removed only by a POST. This matters because
  the session cookie is `SameSite=Lax`, which still sends the cookie on
  cross-site GET navigations: a delete on GET could be triggered by any link
  on another site.
- Keep the authentication guard as it is on both methods:
  `session.get("user_id")`, else `redirect(url_for("login"))`, then
  `get_session_user()`, else `redirect(url_for("login"))`. No `login_required`
  decorator. The guard runs before the expense is looked up, so a signed-out
  visitor is redirected for every id, existing or not.
- An id larger than `MAX_SQLITE_INTEGER` answers 404 before any query, as in
  `edit_expense()`.
- Ownership is checked in SQL: both `get_expense_by_id()` and
  `delete_expense()` filter by `id = ? AND user_id = ?` with
  `session["user_id"]`.
- An expense that does not exist and an expense that belongs to another user
  give the same response, `abort(404)`, on GET and on POST. Nothing is deleted
  in either case.
- On POST, the view calls the `delete_expense()` helper directly and answers
  404 when it returns `False`; it does not need to load the row first. So
  posting the form a second time (or after the row was removed in another
  tab) gives 404, not a second "Expense deleted." message.
- The form has no fields. The expense id comes only from the URL and the
  owner only from the session; an `id` or `user_id` in the POST body is
  ignored.
- On success, `flash("Expense deleted.", "success")` and redirect to
  `url_for("profile")` (Post/Redirect/Get).
- The delete removes exactly one row. It never deletes a user, and never
  another user's expenses.
- The confirmation page formats its values in the view with the existing
  `format_rupees()` and `format_date()`; the description is auto-escaped by
  Jinja (no `|safe`).
- The redirect goes to the unfiltered profile page; carrying the date filter
  through the delete is out of scope.
- No undo, soft delete, bulk delete or "delete" button on the edit page; all
  are out of scope.
- The add- and edit-expense pages must behave exactly as before: their tests
  pass unchanged, apart from the one placeholder test removed above.
- CSRF protection is still out of scope (no form in the app has it yet); do
  not add a dependency for it.
- Tests never touch the real `expense_tracker.db` (use the existing
  `conftest.py` fixtures and helpers).

## Tests to write

### Unit tests (`tests/test_db.py`)
- `delete_expense()` returns `True` and the row is gone
- `delete_expense()` with another user's id returns `False` and leaves the
  row in place
- `delete_expense()` with an id that does not exist returns `False`
- Deleting one expense leaves every other row, and the `users` table,
  unchanged
- Deleting the same expense twice returns `True`, then `False`

### Route tests (`tests/test_delete_expense.py`)
- `GET` and `POST /expenses/<id>/delete` without login redirect to `/login`,
  and the POST deletes nothing
- `GET` while logged in returns 200, shows the expense's date, description,
  category and amount formatted as on the profile page, and deletes nothing
- `GET` for an expense with no description shows "—"
- The confirmation page's form posts to `/expenses/<id>/delete` and its
  "Cancel" link goes to `/profile`
- A POST redirects to `/profile`, and the profile page then shows
  "Expense deleted." and no longer lists the expense
- For the seed user, deleting "Electricity bill" (₹1,850.00) changes the
  total from ₹5,149.00 to ₹3,299.00, the transaction count from 8 to 7, the
  note to "Across 6 categories" and the top category to Shopping
- Deleting a user's only expense brings back the empty state (₹0.00, 0, "—")
- `GET` and `POST` for another user's expense return 404 and delete nothing
- `GET` and `POST` for an id that does not exist return 404, including an id
  above `2**63 - 1`
- Posting the delete a second time returns 404
- A `user_id` or `id` in the POST body is ignored: only the expense in the
  URL is deleted
- A description containing HTML (`<script>`) is shown escaped on the
  confirmation page
- A session whose user was deleted is cleared and redirected to `/login`

### Route tests (`tests/test_profile.py`)
- Each transaction row links to `/expenses/<its id>/delete`, with an
  `aria-label` naming the expense
- A user with no expenses sees no delete links

## Definition of done
- [ ] Signed out, visiting `/expenses/1/delete` redirects to `/login`
- [ ] Signed in as demo@spendly.com / demo123, every row of the transaction history has a "Delete" link next to "Edit"
- [ ] Clicking "Delete" on "Electricity bill" opens a page titled "Delete expense" showing its date, "Electricity bill", Bills and ₹1,850.00
- [ ] Opening that page, or reloading it, deletes nothing: the profile still shows 8 transactions
- [ ] "Cancel" returns to `/profile` without deleting
- [ ] Clicking "Delete expense" returns to `/profile` with the message "Expense deleted."
- [ ] The profile then shows total ₹3,299.00, 7 transactions across 6 categories, top category Shopping, and no "Electricity bill" row or Bills line in the breakdown
- [ ] Reloading the profile page does not repeat the message
- [ ] Going back in the browser and clicking "Delete expense" again shows a 404 page
- [ ] Visiting `/expenses/99999/delete` shows a 404 page
- [ ] Signed in as a second user, visiting the delete URL of a demo-user expense shows the same 404 page, and that expense is still there
- [ ] Deleting a new user's only expense brings back "No expenses yet." and ₹0.00
- [ ] `/expenses/add` and `/expenses/<id>/edit` look and work exactly as before
- [ ] All tests pass: `pytest tests/ -v`
