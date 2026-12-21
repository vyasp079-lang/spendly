import os
import sqlite3
from datetime import date

from flask import Flask, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from database.db import create_user, get_user_by_email, init_db, seed_db
from database.queries import (
    get_category_breakdown,
    get_recent_transactions,
    get_summary_stats,
    get_user_by_id,
)

app = Flask(__name__)
# Needed for flash messages. The fallback is for local development only;
# set SECRET_KEY in the environment for any real deployment.
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-me")

with app.app_context():
    init_db()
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


def format_rupees(amount):
    """Format a number as rupees, for example 1850 -> '₹1,850.00'."""
    return f"₹{amount:,.2f}"


def format_date(iso_date):
    """Format 'YYYY-MM-DD' as '5 Dec 2026' (day without a leading zero)."""
    d = date.fromisoformat(iso_date)
    # Built from d.day because %-d and %#d are platform-specific.
    return f"{d.day} {d.strftime('%b %Y')}"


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

    user_id = session["user_id"]

    user = get_user_by_id(user_id)
    if user is None:
        # The session points at a user who no longer exists.
        session.clear()
        return redirect(url_for("login"))

    summary = get_summary_stats(user_id)
    count = summary["transaction_count"]
    category_count = summary["category_count"]

    if count == 0:
        count_note = "No expenses yet"
        top_category = "—"
        top_note = "Nothing spent yet"
    else:
        noun = "category" if category_count == 1 else "categories"
        count_note = f"Across {category_count} {noun}"
        top_category = summary["top_category"]
        top_note = f"{format_rupees(summary['top_category_total'])} spent"

    stats = [
        {"label": "Total spent", "value": format_rupees(summary["total_spent"]), "note": "All time"},
        {"label": "Transactions", "value": str(count), "note": count_note},
        {"label": "Top category", "value": top_category, "note": top_note},
    ]

    transactions = [
        {
            "date": format_date(tx["date"]),
            "description": tx["description"] or "—",
            "category": tx["category"],
            "amount": format_rupees(tx["amount"]),
        }
        for tx in get_recent_transactions(user_id)
    ]

    categories = [
        {"name": cat["name"], "total": format_rupees(cat["total"]), "percent": cat["percent"]}
        for cat in get_category_breakdown(user_id)
    ]

    return render_template(
        "profile.html",
        user=user,
        stats=stats,
        transactions=transactions,
        categories=categories,
    )


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #

@app.route("/expenses/add")
def add_expense():
    return "Add expense — coming in Step 7"


@app.route("/expenses/<int:id>/edit")
def edit_expense(id):
    return "Edit expense — coming in Step 8"


@app.route("/expenses/<int:id>/delete")
def delete_expense(id):
    return "Delete expense — coming in Step 9"


if __name__ == "__main__":
    app.run(debug=True, port=5001)
