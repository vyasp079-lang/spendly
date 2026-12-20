# Plan: Step 3 — Login and Logout

## Context
The spec `.claude/specs/03-login-and-logout.md` makes `/login` work and replaces the `/logout` placeholder. The sign-in form POSTs, the password is checked against the stored werkzeug hash, and the user is remembered in Flask's session cookie. The navbar shows who is signed in. There are no schema changes, no new SQL, and no new packages.

## Files
- `expense-tracker/app.py`: add the imports, GET+POST `/login`, and the real `/logout`
- `expense-tracker/templates/login.html`: `url_for` action and sticky email
- `expense-tracker/templates/base.html`: signed-in and signed-out navbar states
- `expense-tracker/static/css/style.css`: add `.nav-user`
- `CLAUDE.md`: mark `/login` and `/logout` as complete (Step 3)

`database/db.py` is not touched. `get_user_by_email()` from Step 2 already returns everything needed.

## 1. `app.py`
- Imports: add `session` to the Flask import, and `check_password_hash` from `werkzeug.security`.
- `/login` accepts `methods=["GET", "POST"]`:
  - First, for either method: if `session.get("user_id")` is set, redirect to `url_for("landing")`.
  - GET renders the form.
  - POST reads the email with `.strip().lower()` and the password unchanged (no strip, no length check, so the 7-character `demo123` works).
  - Checks run in this order, and the first failure is the message shown:
    1. Both fields present → "Please enter your email and password."
    2. `get_user_by_email(email)` returns a row and `check_password_hash(user["password_hash"], password)` is true → "Invalid email or password."
  - An unknown email and a wrong password share one code path and one message.
  - On error it renders `login.html` again with `error` and `email`, never the password.
  - On success it calls `session.clear()`, sets `session["user_id"]` and `session["user_name"]` from the row, then `redirect(url_for("landing"))`.
- `/logout` moves out of the placeholder section and up next to `/login`. It calls `session.clear()`, then `flash("You have been signed out.", "success")`, then `redirect(url_for("login"))`. The order matters: clearing after flashing would wipe the flash.
- `/register` gets the same signed-in check as `/login`: a signed-in user is redirected to `url_for("landing")` for both GET and POST. Nothing else in it changes.
- `/profile` and the `/expenses/...` routes stay unchanged. No `login_required` decorator and no `next` parameter are added.

## 2. `templates/login.html`
- Change the form action to `{{ url_for('login') }}`.
- Email input: add `value="{{ email or '' }}"`. The password input gets no `value`.
- The flashed-message block and the `auth-error` block stay as they are. The logout flash uses the `success` category, so it already renders in the green box.

## 3. `templates/base.html`
- Wrap the contents of `.nav-links` in a check on `session.get('user_id')`.
- Signed in: a `<span class="nav-user">` with `session['user_name']` (Jinja autoescapes it), followed by a "Sign out" link to `url_for('logout')`.
- Signed out: the current "Sign in" and "Get started" links, unchanged.
- The "Sign out" link takes the `nav-cta` class. The mobile rule at `style.css:728` hides every `.nav-links` link that is not `.nav-cta`, so a plain link would leave phone users with no way to sign out. This goes slightly beyond the spec, which only says "a Sign out link".

## 4. `static/css/style.css`
- Add `.nav-user` after the `.nav-links a:hover` rule. It uses `var(--ink)` for the colour and inherits the font size and weight from `.nav-links`. It adds no new hex values.

## 5. `CLAUDE.md`
- In the Architecture section, replace "`/login` does not accept POST yet (Step 3)" with a description of the finished behaviour: `/login` accepts GET and POST and stores `user_id` and `user_name` in the session; `/logout` clears the session.
- Remove `/logout` from the list of placeholder routes, and remove `/login` from the list of routes that only render templates.
- Note that `base.html` switches the navbar on `session.get('user_id')`.

## 6. Order of work
1. `app.py`, then check both routes with curl before touching templates.
2. `login.html`.
3. `base.html` and `style.css` together, since the navbar needs both.
4. Run the verification below.
5. `CLAUDE.md` last, once the behaviour is confirmed.

## 7. Verification
- **Browser:** signing in as `demo@spendly.com` / `demo123` redirects to `/` and the navbar shows "Demo User" and "Sign out". The state persists on `/terms` and `/privacy`. Refreshing does not resubmit the form. Visiting `/login` while signed in redirects to `/`.
- **Browser:** "Sign out" redirects to `/login` with the green "You have been signed out." message, which disappears on refresh. The navbar is back to "Sign in" and "Get started".
- **Browser, narrow window:** below the mobile breakpoint the "Sign out" button is still visible.
- **curl:** a wrong password and an unknown email return the identical "Invalid email or password." message with the email still filled in. Empty or whitespace-only fields return "Please enter your email and password." A mixed-case email with spaces signs in. `/logout` with no session returns a redirect, not an error.
- **Regression:** registering a new user still shows "Account created! Please sign in." on `/login`, and that user can then sign in.
- **Session cookie:** decoded, it holds only `user_id`, `user_name` and flash data.
- **CSS:** `style.css` gains no new hex colour values.
