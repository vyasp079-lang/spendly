import os
import sqlite3
from datetime import date
from decimal import Decimal, InvalidOperation

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from flask_wtf.csrf import CSRFError, CSRFProtect
from werkzeug.security import check_password_hash

from config import load_config
from database.db import (
    CATEGORIES,
    create_expense,
    create_user,
    # Renamed because the view below keeps the name delete_expense, which
    # the templates' url_for('delete_expense', ...) depends on.
    delete_expense as delete_expense_row,
    get_db,
    get_user_by_email,
    init_db,
    seed_db,
    update_expense,
)
from database.queries import (
    get_category_breakdown,
    get_expense_by_id,
    get_recent_transactions,
    get_summary_stats,
    get_user_by_id,
)

# Raises RuntimeError when production is asked for without a real SECRET_KEY,
# so the server never starts with a guessable one.
settings = load_config(os.environ)

app = Flask(__name__)
# Signs the session cookie (and so the flash messages) and the CSRF tokens.
app.secret_key = settings["SECRET_KEY"]
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_HTTPONLY"] = True
# Secure cookies are only sent over HTTPS, so this is on in production only.
app.config["SESSION_COOKIE_SECURE"] = settings["SESSION_COOKIE_SECURE"]

# Every POST must carry the csrf_token its form was rendered with.
csrf = CSRFProtect(app)

with app.app_context():
    init_db()
    # The demo user's password is public, so it is created in development only.
    if settings["SEED_DEMO_DATA"]:
        seed_db()


# ------------------------------------------------------------------ #
# Helpers                                                             #
# ------------------------------------------------------------------ #

def validate_registration(name, email, password):
    """Return the first validation error message, or None if input is valid."""
    if not name or not email or not password:
        return "Please fill in all fields."

    local, at, domain = email.rpartition("@")
    if not at or not local or "." not in domain.strip("."):
        return "Please enter a valid email address."

    if len(password) < 8:
        return "Password must be at least 8 characters."

    if get_user_by_email(email) is not None:
        return "An account with that email already exists."

    return None


MAX_EXPENSE_AMOUNT = Decimal("10000000")
MAX_DESCRIPTION_LENGTH = 200
# The largest integer SQLite can store; a bigger id cannot match any row.
MAX_SQLITE_INTEGER = 2**63 - 1


def validate_expense(amount, category, date_text, description):
    """Check the add-expense and edit-expense forms.

    Returns (cleaned, error): a dict of values ready to save and None, or
    None and the first error message.
    """
    amount = (amount or "").strip()
    category = (category or "").strip()
    date_text = (date_text or "").strip()
    description = (description or "").strip()

    if not amount or not category or not date_text:
        return None, "Please fill in the amount, category and date."

    # Decimal keeps the finite and two-decimal checks exact; float("nan")
    # and float("inf") would otherwise parse without complaint.
    try:
        value = Decimal(amount)
    except InvalidOperation:
        value = None
    if value is None or not value.is_finite() or value <= 0:
        return None, "Please enter an amount greater than zero."
    try:
        too_precise = value != value.quantize(Decimal("0.01"))
    except InvalidOperation:
        # Too many digits to quantize (for example 1e40): caught as too large below.
        too_precise = False
    if too_precise:
        return None, "Amounts can have at most two decimal places."
    if value > MAX_EXPENSE_AMOUNT:
        return None, "That amount is too large."

    if category not in CATEGORIES:
        return None, "Please choose a category from the list."

    try:
        spent_on = date.fromisoformat(date_text)
    except ValueError:
        return None, "Please enter a valid date."
    if spent_on > date.today():
        return None, "The date cannot be in the future."

    if len(description) > MAX_DESCRIPTION_LENGTH:
        return (
            None,
            f"Descriptions can be at most {MAX_DESCRIPTION_LENGTH} characters.",
        )

    cleaned = {
        "amount": float(value),
        "category": category,
        "date": spent_on.isoformat(),
        # NULL rather than '', so the profile page shows "—".
        "description": description or None,
    }
    return cleaned, None


def get_session_user():
    """Return the signed-in user, or None when the session's user is gone.

    Call it after the session.get("user_id") check. A session that points
    at a user who no longer exists is cleared.
    """
    user = get_user_by_id(session["user_id"])
    if user is None:
        session.clear()
    return user


def read_expense_form():
    """Return the expense form's fields as typed, with outer spaces removed."""
    return {
        field: request.form.get(field, "").strip()
        for field in ("amount", "category", "date", "description")
    }


def render_expense_form(form, error=None, template="add_expense.html", expense_id=None):
    """Render the add- or edit-expense form with the values to show in its fields.

    The edit form also needs expense_id, to build the URL it posts to.
    """
    return render_template(
        template,
        expense_id=expense_id,
        categories=CATEGORIES,
        today=date.today().isoformat(),
        max_description=MAX_DESCRIPTION_LENGTH,
        form=form,
        error=error,
    )


def format_rupees(amount):
    """Format a number as rupees, for example 1850 -> '₹1,850.00'."""
    return f"₹{amount:,.2f}"


def format_date(iso_date):
    """Format 'YYYY-MM-DD' as '5 Dec 2026' (day without a leading zero)."""
    d = date.fromisoformat(iso_date)
    # Built from d.day because %-d and %#d are platform-specific.
    return f"{d.day} {d.strftime('%b %Y')}"


def format_expense(row):
    """One expense row as the strings the templates show."""
    return {
        "date": format_date(row["date"]),
        "description": row["description"] or "—",
        "category": row["category"],
        "amount": format_rupees(row["amount"]),
    }


def parse_date_filter(date_from, date_to):
    """Clean the profile page's date filter.

    Returns (date_from, date_to, error). Each date comes back as a
    'YYYY-MM-DD' string, or None when it is empty, missing or not a date.
    error is a message for the user, or None when the filter is usable.
    """
    start, start_ok = _parse_one_date(date_from)
    end, end_ok = _parse_one_date(date_to)

    error = None
    if not (start_ok and end_ok):
        error = "Please enter valid dates."
    elif start and end and start > end:
        error = "The start date must be on or before the end date."

    # Re-formatted so the query always compares 'YYYY-MM-DD' text.
    return (
        start.isoformat() if start else None,
        end.isoformat() if end else None,
        error,
    )


def _parse_one_date(value):
    """Return (date, is_valid) for one filter field.

    An empty or missing value is valid and gives (None, True); text that
    is not a date gives (None, False).
    """
    value = (value or "").strip()
    if not value:
        return None, True
    try:
        return date.fromisoformat(value), True
    except ValueError:
        return None, False


def format_period(date_from=None, date_to=None):
    """Describe a date range in words, for example 'From 5 Dec 2026'."""
    if date_from and date_to:
        return f"{format_date(date_from)} – {format_date(date_to)}"
    if date_from:
        return f"From {format_date(date_from)}"
    if date_to:
        return f"Up to {format_date(date_to)}"
    return "All time"


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #

@app.route("/")
def landing():
    return render_template("landing.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("profile"))

    if request.method == "GET":
        return render_template("register.html")

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    error = validate_registration(name, email, password)
    if error is None:
        try:
            create_user(name, email, password)
        except sqlite3.IntegrityError:
            error = "An account with that email already exists."

    if error:
        return render_template("register.html", error=error, name=name, email=email)

    flash("Account created! Please sign in.", "success")
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("profile"))

    if request.method == "GET":
        return render_template("login.html")

    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    error = None
    if not email or not password:
        error = "Please enter your email and password."
    else:
        user = get_user_by_email(email)
        # One message for both cases, so the form doesn't reveal
        # which emails are registered.
        if user is None or not check_password_hash(user["password_hash"], password):
            error = "Invalid email or password."

    if error:
        return render_template("login.html", error=error, email=email)

    session.clear()
    session["user_id"] = user["id"]
    session["user_name"] = user["name"]
    return redirect(url_for("profile"))


@app.route("/logout")
def logout():
    # Clear first: flashes live in the session, so clearing afterwards
    # would wipe the message.
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("login"))


@app.route("/profile")
def profile():
    if not session.get("user_id"):
        return redirect(url_for("login"))

    user = get_session_user()
    if user is None:
        return redirect(url_for("login"))

    user_id = session["user_id"]

    date_from, date_to, filter_error = parse_date_filter(
        request.args.get("date_from"), request.args.get("date_to")
    )
    # A filter with an error is not applied: the page shows all-time data,
    # while the inputs keep whatever valid dates the user typed.
    filter_active = filter_error is None and bool(date_from or date_to)
    applied_dates = (
        {"date_from": date_from, "date_to": date_to} if filter_active else {}
    )

    summary = get_summary_stats(user_id, **applied_dates)
    count = summary["transaction_count"]
    category_count = summary["category_count"]

    if count == 0:
        empty_suffix = "in this period" if filter_active else "yet"
        count_note = f"No expenses {empty_suffix}"
        top_category = "—"
        top_note = f"Nothing spent {empty_suffix}"
    else:
        noun = "category" if category_count == 1 else "categories"
        count_note = f"Across {category_count} {noun}"
        top_category = summary["top_category"]
        top_note = f"{format_rupees(summary['top_category_total'])} spent"

    stats = [
        {
            "label": "Total spent",
            "value": format_rupees(summary["total_spent"]),
            "note": format_period(**applied_dates),
        },
        {"label": "Transactions", "value": str(count), "note": count_note},
        {"label": "Top category", "value": top_category, "note": top_note},
    ]

    transactions = [
        {
            **format_expense(tx),
            "id": tx["id"],
            # Name the row for screen readers, where "Edit" or "Delete"
            # alone would not.
            "edit_label": f"Edit {tx['description'] or 'expense'}",
            "delete_label": f"Delete {tx['description'] or 'expense'}",
        }
        for tx in get_recent_transactions(user_id, **applied_dates)
    ]

    categories = [
        {"name": cat["name"], "total": format_rupees(cat["total"]), "percent": cat["percent"]}
        for cat in get_category_breakdown(user_id, **applied_dates)
    ]

    return render_template(
        "profile.html",
        user=user,
        stats=stats,
        transactions=transactions,
        categories=categories,
        date_from=date_from or "",
        date_to=date_to or "",
        filter_active=filter_active,
        filter_error=filter_error,
    )


@app.route("/expenses/add", methods=["GET", "POST"])
def add_expense():
    if not session.get("user_id"):
        return redirect(url_for("login"))

    if get_session_user() is None:
        return redirect(url_for("login"))

    if request.method == "GET":
        today = date.today().isoformat()
        return render_expense_form(
            {"amount": "", "category": "", "date": today, "description": ""}
        )

    # user_id is never read from the form: the expense belongs to the session's user.
    form = read_expense_form()
    cleaned, error = validate_expense(
        form["amount"], form["category"], form["date"], form["description"]
    )

    if error:
        return render_expense_form(form, error)

    create_expense(session["user_id"], **cleaned)
    flash("Expense added.", "success")
    return redirect(url_for("profile"))


@app.route("/expenses/<int:id>/edit", methods=["GET", "POST"])
def edit_expense(id):
    if not session.get("user_id"):
        return redirect(url_for("login"))

    if get_session_user() is None:
        return redirect(url_for("login"))

    # sqlite3 raises OverflowError for a larger id, which would be a 500.
    if id > MAX_SQLITE_INTEGER:
        abort(404)

    # Filtered by the session's user, so a missing expense and another
    # user's expense both end in the same 404.
    expense = get_expense_by_id(id, session["user_id"])
    if expense is None:
        abort(404)

    if request.method == "GET":
        form = {
            "amount": f"{expense['amount']:.2f}",
            "category": expense["category"],
            "date": expense["date"],
            "description": expense["description"] or "",
        }
        return render_expense_form(form, template="edit_expense.html", expense_id=id)

    # The id comes from the URL and the owner from the session, never the form.
    form = read_expense_form()
    cleaned, error = validate_expense(
        form["amount"], form["category"], form["date"], form["description"]
    )

    if error:
        return render_expense_form(
            form, error, template="edit_expense.html", expense_id=id
        )

    if not update_expense(id, session["user_id"], **cleaned):
        # The expense was removed between loading the form and saving it.
        abort(404)

    flash("Expense updated.", "success")
    return redirect(url_for("profile"))


@app.route("/expenses/<int:id>/delete", methods=["GET", "POST"])
def delete_expense(id):
    if not session.get("user_id"):
        return redirect(url_for("login"))

    if get_session_user() is None:
        return redirect(url_for("login"))

    # sqlite3 raises OverflowError for a larger id, which would be a 500.
    if id > MAX_SQLITE_INTEGER:
        abort(404)

    # Anything but a POST only shows the confirmation page, because browsers
    # send the session cookie on cross-site GETs. Testing for POST, not for
    # GET, matters: Flask also routes HEAD here, and HEAD must not delete.
    if request.method != "POST":
        expense = get_expense_by_id(id, session["user_id"])
        if expense is None:
            abort(404)
        return render_template(
            "delete_expense.html",
            expense_id=id,
            expense=format_expense(expense),
        )

    # Filtered by the session's user, so a missing expense, another user's
    # expense and a second submit of the same form all end in the same 404.
    if not delete_expense_row(id, session["user_id"]):
        abort(404)

    flash("Expense deleted.", "success")
    return redirect(url_for("profile"))


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


@app.route("/health")
def health():
    """For the host's health check: says only whether the database opens."""
    try:
        conn = get_db()
        try:
            conn.execute("SELECT 1")
        finally:
            conn.close()
    except sqlite3.Error:
        return "unavailable", 503, {"Content-Type": "text/plain; charset=utf-8"}
    return "ok", 200, {"Content-Type": "text/plain; charset=utf-8"}


# ------------------------------------------------------------------ #
# Error pages                                                         #
# ------------------------------------------------------------------ #

@app.errorhandler(CSRFError)
def csrf_error(error):
    return render_template("400.html"), 400


@app.errorhandler(404)
def not_found(error):
    return render_template("404.html"), 404


@app.errorhandler(500)
def server_error(error):
    return render_template("500.html"), 500


if __name__ == "__main__":
    app.run(debug=settings["DEBUG"], port=settings["PORT"])
