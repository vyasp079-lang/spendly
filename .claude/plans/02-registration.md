# Plan: Step 2 — Registration

## Context
The spec `.claude/specs/02-registration.md` makes `/register` work: the form POSTs, the input is checked, and a user is stored with a hashed password. On success the user is redirected to `/login` with a message. There are no schema changes and no new packages.

## Files
- `expense-tracker/database/db.py`: add `get_user_by_email()` and `create_user()`
- `expense-tracker/app.py`: add the secret key, the imports, `validate_registration()`, and GET+POST `/register`
- `expense-tracker/templates/register.html`: `url_for` action, sticky values, `minlength`
- `expense-tracker/templates/login.html`: show flashed messages
- `expense-tracker/static/css/style.css`: add `.auth-success`

## 1. `database/db.py`
- `get_user_by_email(email)` runs `SELECT * FROM users WHERE email = ?` and returns a `sqlite3.Row` or `None`. It closes the connection in `finally`.
- `create_user(name, email, password)` runs `INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)` with `generate_password_hash(password)`. It commits, returns `lastrowid`, and closes the connection in `finally`. It doesn't catch `IntegrityError`; that goes up to the route.

## 2. `app.py`
- Imports: `request`, `redirect`, `url_for`, `flash`, `os`, `sqlite3`, and the two new db helpers.
- `app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-me")`, with a dev-only comment.
- `validate_registration(name, email, password)` returns the first error message or `None`, checking in this order:
  1. All fields present → "Please fill in all fields."
  2. Email has a non-empty local part before `@`, and the domain after the last `@` contains an inner `.` → "Please enter a valid email address."
  3. `len(password) >= 8` → "Password must be at least 8 characters."
  4. `get_user_by_email(email)` is `None` → "An account with that email already exists."
- `/register` accepts `methods=["GET", "POST"]`:
  - GET renders the form.
  - POST strips the name and email, lowercases the email, and validates. It then calls `create_user`, catching `sqlite3.IntegrityError` and turning it into the duplicate-email message.
  - On error it renders `register.html` again with `error`, `name` and `email`, never the password.
  - On success it calls `flash("Account created! Please sign in.", "success")` and then `redirect(url_for("login"))`.
- `/login` and all the other routes stay unchanged.

## 3. `templates/register.html`
- Change the form action to `{{ url_for('register') }}`.
- Name input: add `value="{{ name or '' }}"`. Email input: add `value="{{ email or '' }}"`.
- Password input: add `minlength="8"`. It gets no `value`.

## 4. `templates/login.html`
- Inside `.auth-card`, before the error block, loop over `get_flashed_messages(with_categories=true)`.
- Category `success` uses the `auth-success` class. Any other category uses `auth-error`.

## 5. `static/css/style.css`
- Add `.auth-success` after `.auth-error`. It mirrors `.auth-error` using `var(--accent-light)`, `var(--accent)`, `var(--border)` and `var(--radius-sm)`, and adds no new hex values.

## 6. Verification
- **Browser:** a valid signup redirects to `/login` and shows the green message, which disappears on refresh.
- **curl:** empty fields, a bad email, a short password and a duplicate email in mixed case each show the right error, with the name and email still filled in.
- **Database:** the new row has a lowercased email and a hashed password. A duplicate attempt adds no row. The demo user is intact.
- **SQL:** every statement uses `?` placeholders.
