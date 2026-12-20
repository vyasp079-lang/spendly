# Spec: Login and Logout

## Overview
Make the existing `/login` page work and replace the `/logout` placeholder. Right now the sign-in form posts to a route that only accepts GET, so accounts created in Step 2 cannot be used. After this step the route accepts the form's POST, looks the user up by email, checks the password against the stored werkzeug hash, and remembers the signed-in user in Flask's signed session cookie. `/logout` clears that session. The navbar changes to show who is signed in and offers a sign-out link. This is the first step that gives the app a "current user", which the profile page (Step 4) and every expense feature after it depend on.

## Depends on
- **Step 1 — Database setup**: `get_db()` and the `users` table (`id`, `name`, `email`, `password_hash`) in `database/db.py`, plus the seeded demo user.
- **Step 2 — Registration**: `get_user_by_email()` in `database/db.py`, `app.secret_key` in `app.py` (sessions need it), and the flashed-message block already in `templates/login.html`.

## Routes
- `GET /login` — show the sign-in form (already exists; it now also accepts POST). A user who is already signed in is redirected to `/` — public
- `POST /login` — check the email and password. On success, store the user in the session and redirect to `/`. On failure, show the form again with an error — public
- `GET /logout` — clear the session and redirect to `/login` with a "signed out" flash. It replaces the placeholder string and works the same whether or not anyone is signed in — public

No new routes. The endpoint names stay `login` and `logout`, so the existing `url_for('login')` calls in `base.html` and `app.py` keep working.

## Database changes
No database changes. The `users` table already holds `email` and `password_hash`, and `get_user_by_email()` already returns the row needed to check a password. No new functions are needed in `database/db.py`.

## Templates
- **Create:** none
- **Modify:**
  - `templates/login.html` — change `action="/login"` to `action="{{ url_for('login') }}"`. Add `value="{{ email or '' }}"` to the email input so it survives a failed submit. Keep the existing flashed-message block and `auth-error` block as they are.
  - `templates/base.html` — make `.nav-links` depend on the session. When `session.get('user_id')` is set, show the user's name (`session['user_name']`, in a `nav-user` span) and a "Sign out" link to `url_for('logout')`. Otherwise show the current "Sign in" and "Get started" links unchanged.

## Files to change
- `expense-tracker/app.py` — import `session` from Flask and `check_password_hash` from `werkzeug.security`, make `/login` accept `GET` and `POST` and add the sign-in logic, and replace the `/logout` placeholder with the real route
- `expense-tracker/templates/login.html` — `url_for` action and sticky email
- `expense-tracker/templates/base.html` — signed-in and signed-out navbar states
- `expense-tracker/static/css/style.css` — add a `.nav-user` style next to the other `.nav-*` rules
- `CLAUDE.md` — update the Architecture notes: `/login` and `/logout` are complete (Step 3)

## Files to create
- `.claude/specs/03-login-and-logout.md` (this file)

## New dependencies
No new dependencies. Flask's `session` and `werkzeug.security.check_password_hash` are already installed. Do not add Flask-Login.

## Rules for implementation
- No SQLAlchemy or ORMs. Use raw `sqlite3` through the existing `database/db.py` functions only.
- Parameterised queries only (`?` placeholders). This step should not need any new SQL; reuse `get_user_by_email()`.
- Passwords hashed with werkzeug. Verify with `check_password_hash(user["password_hash"], password)`. Never compare, store, log or flash the plain password.
- Use CSS variables and never hardcode hex values. `.nav-user` should use existing variables such as `var(--ink)` and `var(--font-body)`.
- All templates extend `base.html`.
- Normalise input the same way registration does: `.strip().lower()` the email. Do not strip the password.
- Validation runs in this order, and the first failure is the message shown:
  1. Both fields present → "Please enter your email and password."
  2. User exists and the password matches → "Invalid email or password."
- Use the same "Invalid email or password." message for an unknown email and for a wrong password, so the form does not reveal which emails are registered.
- Do not apply the 8-character minimum from registration at sign-in. The seeded demo password `demo123` is 7 characters and must still work.
- Show a failed form again with `render_template("login.html", error=..., email=...)`. Never send the password back into the template.
- On success, call `session.clear()` first, then set `session["user_id"]` and `session["user_name"]` from the database row, then `redirect(url_for("landing"))` (Post/Redirect/Get). Store nothing else in the session, and never the password or its hash.
- `/logout` calls `session.clear()`, then `flash("You have been signed out.", "success")`, then `redirect(url_for("login"))`. Clear before flashing, or the flash is wiped with the rest of the session.
- `GET /login` for a signed-in user redirects to `url_for("landing")` without rendering the form.
- Do not add a `next` redirect parameter. Redirect targets are fixed, which rules out open redirects.
- Do not add a `login_required` decorator or protect any route yet. That belongs to Step 4, when `/profile` becomes a real page.
- `/register` (GET and POST) also redirects a signed-in user to `url_for("landing")`. Nothing else in it changes.
- Keep `/profile` and the `/expenses/...` routes and their placeholder text unchanged.

## Definition of done
- [ ] `python app.py` starts without errors, and `GET /login` shows the form as before.
- [ ] Signing in as `demo@spendly.com` / `demo123` redirects to `/`, and the navbar shows "Demo User" and a "Sign out" link in place of "Sign in" and "Get started".
- [ ] The signed-in navbar persists across `/`, `/terms` and `/privacy`.
- [ ] Signing in with the email in different case or with surrounding spaces (for example ` Demo@Spendly.com `) also works.
- [ ] A user created through `/register` can sign in with the password they chose.
- [ ] A wrong password shows "Invalid email or password.", keeps the email filled in, leaves the password empty, and does not sign the user in.
- [ ] An unregistered email shows exactly the same "Invalid email or password." message.
- [ ] Empty or whitespace-only fields (with browser validation bypassed, for example via curl) show "Please enter your email and password."
- [ ] Refreshing the page after a successful sign-in does not resubmit the form.
- [ ] Visiting `/login` or `/register` while signed in redirects to `/`.
- [ ] Clicking "Sign out" redirects to `/login`, which shows "You have been signed out." in the green success box, and the navbar is back to "Sign in" and "Get started".
- [ ] Refreshing `/login` after signing out does not show the flash message again.
- [ ] Visiting `/logout` while signed out does not raise an error.
- [ ] The registration flash "Account created! Please sign in." still appears on `/login` after registering.
- [ ] The session cookie contains no password or password hash (decode it in devtools to confirm only `user_id`, `user_name` and flash data are present).
- [ ] `style.css` gains no new hex colour values.
