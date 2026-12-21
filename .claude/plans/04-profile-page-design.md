# Plan: Step 4 — Profile Page (static design)

## Context
- Follows the current `.claude/specs/04-profile-page-design.md`: a fully designed `/profile` page fed by hardcoded data, with no database queries until Step 5.
- Branch `feature/profile-page-design` already exists and holds only the untracked spec.
- No schema changes, no new SQL, no new packages, no new JavaScript.

## Files
- `expense-tracker/app.py`: replace the `/profile` stub.
- `expense-tracker/templates/profile.html`: new template.
- `expense-tracker/static/css/style.css`: new "Profile page" section. The spec's file list omits this, but "no inline styles" and "badges use a CSS class" require it.
- `CLAUDE.md`: mark `/profile` as a static design page (Step 4).
- `database/db.py` and `base.html` are not touched.

## 1. `app.py`
- Move `/profile` out of the placeholder section, next to `/logout`.
- Guard inline as the spec says: if `session.get("user_id")` is missing, `redirect(url_for("login"))`. No decorator, no flash, no `next` parameter.
- Build hardcoded context in the view and pass it to `profile.html`:
  - `user`: name "Demo User", email `demo@spendly.com`, initials "DU", member since "December 2026".
  - `stats`: total spent ₹5,149.00, 8 transactions, top category "Bills".
  - `transactions`: all 8 seed expenses (date, description, category, amount), so the table agrees with the stats.
  - `categories`: all 7 categories (name, total, percent of spend) for the breakdown bars.
- Amounts are passed as pre-formatted rupee strings, so the template does no maths.
- `/expenses/...` placeholders stay unchanged.

## 2. `templates/profile.html`
- Extends `base.html`; fills `title` and `content`.
- Top to bottom inside one centred container:
  1. User info card: initials avatar, name, email, "Member since".
  2. Summary stats row: three stat cards.
  3. Transaction history: a real `<table>` with date, description, category badge, right-aligned amount.
  4. Category breakdown: one row per category with name, total and a progress bar.
- Badge class comes from the category name, for example `profile-badge-food`.
- Bars are native `<progress value max="100">` elements styled in CSS, which gives exact widths without inline styles.

## 3. `static/css/style.css`
- Add a "Profile page" section before the Footer section; every class is prefixed `profile-`.
- Reuse existing tokens only: `--paper-card`, `--border`, `--border-soft`, `--ink*`, `--accent`, `--accent-light`, `--accent-2`, `--accent-2-light`, `--danger`, `--danger-light`, `--radius-*`, `--font-display`, `--font-body`.
- Cards match `.auth-card` and `.legal-card` (white, 1px border, `--radius-md`). Headings and stat numbers use `--font-display`.
- Badges use the three existing tint pairs (accent, accent-2, danger) plus a neutral `--paper-warm`; no new hex values.
- Mobile (existing 600px breakpoint): stat cards stack, the table's date column hides, padding shrinks.

## 4. `CLAUDE.md`
- Architecture: `/profile` now renders `profile.html` with hardcoded data and redirects signed-out users to `/login`; real data comes in Step 5.
- Remove `/profile` from the placeholder-route list.

## 5. Order of work
1. `app.py`, then check the redirect and the 200 with curl.
2. `profile.html` and `style.css` together.
3. Verify, then update `CLAUDE.md`.

## 6. Verification
- Signed out: `/profile` returns a redirect to `/login`.
- Signed in as `demo@spendly.com` / `demo123`: `/profile` returns 200 and shows the info card, three stats, eight table rows and seven breakdown rows.
- Navbar still shows the name and "Sign out".
- `profile.html` contains no hex values and no `style=` attributes; `style.css` gains no new hex values.
- At 375px wide nothing scrolls sideways.
- `/`, `/login`, `/register`, `/logout`, `/terms` and `/privacy` behave as before.

## Open points
- Every signed-in user sees "Demo User" on this page while the navbar shows their real name. That is what the spec asks for until Step 5.
- The navbar name is not turned into a profile link, since the spec does not ask for it; the page is reachable only by URL.
