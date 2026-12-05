# Spec: Registration

## Overview
Make the existing `/register` page work. Right now it only renders a form that has nowhere to go. After this step the route accepts the form's POST, checks the name, email and password, hashes the password with werkzeug, and stores the new user in the `users` table that Step 1 created. On success the user is sent to the sign-in page with a confirmation message. On failure the form is shown again with a clear error and the name and email still filled in. This is the first feature that writes user data. Login and logout (Step 3) build on it, because there has to be a way to create accounts before anyone can sign in to one.

## Depends on
- **Step 1 — Database setup**: `get_db()`, `init_db()` and the `users` table (`id`, `name`, `email UNIQUE`, `password_hash`, `created_at`) in `database/db.py`.

## Routes
- `GET /register` — show the registration form (already exists; it now also accepts POST) — public
- `POST /register` — validate the input, create the user, then redirect to `/login` with a success flash. If validation fails, show the form again with an error — public

The endpoint name stays `register`, so `url_for('register')` in `base.html` and `login.html` keeps working.

## Database changes
No database changes. The `users` table in `database/db.py` already has every column needed, and `email` already has a `UNIQUE` constraint.

Add two helper functions to `database/db.py`. These are new functions, not schema changes:
- `get_user_by_email(email)` — returns the matching `users` row or `None`
- `create_user(name, email, password)` — hashes the password with `generate_password_hash`, inserts the row, and returns the new user's `id`

## Templates
- **Create:** none
- **Modify:**
  - `templates/register.html` — keep the existing markup and `auth-error` block. Add `value="{{ name or '' }}"` and `value="{{ email or '' }}"` so that input survives a failed submit. Add `minlength="8"` to the password input. Change `action="/register"` to `action="{{ url_for('register') }}"`.
  - `templates/login.html` — just above the form inside `.auth-card`, render the flashed messages from `get_flashed_messages(with_categories=true)`. Category `success` uses a new `auth-success` class.

## Files to change
- `expense-tracker/app.py` — set `app.secret_key` (needed for `flash`), import `request`, `redirect`, `url_for` and `flash`, make `/register` accept `GET` and `POST`, and add the validation and create logic
- `expense-tracker/database/db.py` — add `get_user_by_email()` and `create_user()`
- `expense-tracker/templates/register.html` — sticky values, `minlength`, `url_for` action
- `expense-tracker/templates/login.html` — show flashed messages
- `expense-tracker/static/css/style.css` — add an `.auth-success` style next to `.auth-error`

## Files to create
- `.claude/specs/02-registration.md` (this file)

## New dependencies
No new dependencies. Flask's `flash`/`session` and `werkzeug.security` are already installed.

## Rules for implementation
- No SQLAlchemy or ORMs. Use raw `sqlite3` through `get_db()` only.
- Parameterised queries only (`?` placeholders). Never build SQL with f-strings, `%` or `.format()`.
- Hash passwords with werkzeug's `generate_password_hash`. Never store or log the plain password.
- Use CSS variables and never hardcode hex values. `.auth-success` should use `var(--accent)`, `var(--accent-light)` and the existing radius variables, mirroring `.auth-error`.
- All templates extend `base.html`.
- Read `app.secret_key` from the `SECRET_KEY` environment variable, falling back to a clearly labelled dev-only default.
- Normalise input before validating: `.strip()` the name and email, and lowercase the email.
- Validation runs in this order, and the first failure is the message shown:
  1. All three fields present → "Please fill in all fields."
  2. Email contains `@` and a `.` after it → "Please enter a valid email address."
  3. Password is at least 8 characters → "Password must be at least 8 characters."
  4. Email not already registered → "An account with that email already exists."
- Also catch `sqlite3.IntegrityError` from the insert and show the duplicate-email message, so a race between check and insert cannot cause a 500.
- Show a failed form again with `render_template("register.html", error=..., name=..., email=...)`. Never send the password back into the template.
- On success, use a redirect (Post/Redirect/Get) with `flash("Account created! Please sign in.", "success")` and then `redirect(url_for("login"))`.
- Always close database connections, using `try/finally` like the existing `db.py` functions.
- Don't log the user in or touch `session["user_id"]`. That belongs to Step 3.
- Keep every other route and its placeholder text unchanged.

## Definition of done
- [ ] `python app.py` starts without errors, and `GET /register` shows the form as before.
- [ ] Submitting a valid new name, email and password (8 or more characters) redirects to `/login`, which shows "Account created! Please sign in." in a green success box.
- [ ] After that, `users` holds the new row. The email is stored lowercased, and `password_hash` starts with a werkzeug scheme prefix (for example `scrypt:` or `pbkdf2:`), not the plain password.
- [ ] Refreshing `/login` after the redirect doesn't show the flash message again, and doesn't resubmit the form.
- [ ] Registering again with the same email in different case (for example `Demo@Spendly.com`) shows "An account with that email already exists." and creates no new row.
- [ ] A password shorter than 8 characters (with browser validation bypassed, for example via devtools or curl) shows "Password must be at least 8 characters."
- [ ] An email without `@` (via curl) shows "Please enter a valid email address."
- [ ] Empty or whitespace-only fields (via curl) show "Please fill in all fields."
- [ ] After any validation error, the name and email fields stay filled in and the password field is empty.
- [ ] The demo user `demo@spendly.com` still exists and the seed data is untouched.
- [ ] Every SQL statement added in this step uses `?` placeholders.
- [ ] `style.css` gains no new hex colour values.
