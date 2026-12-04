# Plan: Step 1 — Database Setup

## Context
The spec (`.claude/01-database-setup.md`, which sits in `.claude/` and not in `.claude/specs/`) asks for the SQLite data layer that every later step depends on. `expense-tracker/database/db.py` is only a comment stub right now, and `app.py` never touches a database. When this step is done, the app creates `expense_tracker.db` on startup with a `users` table and an `expenses` table, and seeds it once with a demo user and 8 sample expenses. No routes change.

After approval, the first action is to copy this plan to `.claude/plans/01-database-setup.md`, as requested.

## Files
- `expense-tracker/database/db.py`: replace the stub with the full implementation.
- `expense-tracker/app.py`: add the imports and the startup calls.
- `expense-tracker/database/__init__.py`: leave as is. It's empty, which is fine because it only marks `database` as a package, so `from database.db import ...` works.

## `database/db.py`
- Imports: `sqlite3`, `os`, `datetime.date`, `werkzeug.security.generate_password_hash`.
- `DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "expense_tracker.db")`. This puts the file in `expense-tracker/`, the same name `.gitignore` already ignores, and the path doesn't depend on the current working directory.
- `CATEGORIES`: a module-level list of exactly Food, Transport, Bills, Health, Entertainment, Shopping, Other. Later steps can reuse it.
- **`get_db()`**: `sqlite3.connect(DB_PATH)`, then `conn.row_factory = sqlite3.Row` and `conn.execute("PRAGMA foreign_keys = ON")`. Returns `conn`.
- **`init_db()`**: opens a connection and runs one `executescript` with both tables:
  - `users(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, created_at TEXT DEFAULT (datetime('now')))`
  - `expenses(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id), amount REAL NOT NULL, category TEXT NOT NULL, date TEXT NOT NULL, description TEXT, created_at TEXT DEFAULT (datetime('now')))`
  - Then commit and close. The script has no `ON DELETE CASCADE` and no CHECK constraints, because the spec doesn't ask for them.
- **`seed_db()`**:
  1. If `SELECT COUNT(*) FROM users` returns more than 0, return early.
  2. Insert the demo user with a `?` placeholder query: `("Demo User", "demo@spendly.com", generate_password_hash("demo123"))`. Take `cursor.lastrowid` as `user_id`.
  3. Build 8 expenses for the current month with `date.today().replace(day=d).isoformat()`. Use days in 1–28 (for example 1, 3, 5, 8, 12, 16, 20, 25) so the dates are valid in every month. Cover all 7 categories, with Food appearing twice. Use realistic ₹ amounts as floats, such as 450.0 for groceries, 120.0 for an auto ride and 1850.0 for an electricity bill. Each expense gets a short description.
  4. Insert the rows with `executemany` and `?` placeholders, then commit and close.
- All SQL uses parameter placeholders, never f-strings or `%` formatting.

## `app.py`
- Add `from database.db import get_db, init_db, seed_db` below the Flask import. `get_db` is imported now for the later steps, as the spec says.
- After `app = Flask(__name__)`, add:
  ```python
  with app.app_context():
      init_db()
      seed_db()
  ```
- Leave every route untouched.

## Verification
Run all of these from `expense-tracker/` with `../.venv/Scripts/python`:
1. `python app.py` should start cleanly on :5001, and `expense_tracker.db` should appear. `/`, `/login` and the other pages should still render.
2. A Python one-liner should show:
   - `users` count = 1
   - `expenses` count = 8
   - 7 distinct categories
   - all dates matching `YYYY-MM-DD` in the current month
   - `password_hash` starting with `scrypt:` or `pbkdf2:`
3. Restart the app (or call `seed_db()` again). The counts should still be 1 and 8.
4. Constraint checks through `get_db()`:
   - inserting `demo@spendly.com` again should raise `sqlite3.IntegrityError` (UNIQUE)
   - inserting an expense with `user_id=999` should raise `IntegrityError` (FOREIGN KEY)
5. Suggested commit: `database: add sqlite schema, init and seed`.
