import os
import sqlite3

from flask import Flask, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from database.db import create_user, get_db, get_user_by_email, init_db, seed_db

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

    # Step 4 is design only: everything below is hardcoded sample data.
    # Step 5 replaces it with queries for the signed-in user.
    user = {
        "name": "Demo User",
        "email": "demo@spendly.com",
        "initials": "DU",
        "member_since": "December 2026",
    }

    stats = [
        {"label": "Total spent", "value": "₹5,149.00", "note": "This month"},
        {"label": "Transactions", "value": "8", "note": "Across 7 categories"},
        {"label": "Top category", "value": "Bills", "note": "₹1,850.00 spent"},
    ]

    transactions = [
        {"date": "25 Dec 2026", "description": "Gift wrapping", "category": "Other", "amount": "₹200.00"},
        {"date": "20 Dec 2026", "description": "Dinner with friends", "category": "Food", "amount": "₹280.00"},
        {"date": "16 Dec 2026", "description": "New kurta", "category": "Shopping", "amount": "₹1,299.00"},
        {"date": "12 Dec 2026", "description": "Movie tickets", "category": "Entertainment", "amount": "₹350.00"},
        {"date": "8 Dec 2026", "description": "Pharmacy - medicines", "category": "Health", "amount": "₹600.00"},
        {"date": "5 Dec 2026", "description": "Electricity bill", "category": "Bills", "amount": "₹1,850.00"},
        {"date": "3 Dec 2026", "description": "Auto ride to office", "category": "Transport", "amount": "₹120.00"},
        {"date": "1 Dec 2026", "description": "Weekly groceries", "category": "Food", "amount": "₹450.00"},
    ]

    # percent is each category's share of the ₹5,149.00 total.
    categories = [
        {"name": "Bills", "total": "₹1,850.00", "percent": 36},
        {"name": "Shopping", "total": "₹1,299.00", "percent": 25},
        {"name": "Food", "total": "₹730.00", "percent": 14},
        {"name": "Health", "total": "₹600.00", "percent": 12},
        {"name": "Entertainment", "total": "₹350.00", "percent": 7},
        {"name": "Other", "total": "₹200.00", "percent": 4},
        {"name": "Transport", "total": "₹120.00", "percent": 2},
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
