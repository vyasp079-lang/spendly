"""Read-only queries behind the profile page.

Every function takes the signed-in user's id and filters by it, so a user
only ever sees their own rows. Values are returned raw (floats, ISO date
strings); app.py formats them for display.
"""

from datetime import datetime

from database.db import get_db


def get_user_by_id(user_id):
    """Return the user's profile-card details as a dict, or None if not found."""
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT name, email, created_at FROM users WHERE id = ?", (user_id,)
        ).fetchone()
    finally:
        conn.close()

    if row is None:
        return None

    # First letter of the first two words: "Demo User" -> "DU", "Asha" -> "A".
    initials = "".join(word[0] for word in row["name"].split()[:2]).upper()

    # created_at is stored by SQLite as "YYYY-MM-DD HH:MM:SS".
    created = datetime.strptime(row["created_at"], "%Y-%m-%d %H:%M:%S")

    return {
        "name": row["name"],
        "email": row["email"],
        "initials": initials,
        "member_since": created.strftime("%B %Y"),
    }


def _date_clause(date_from, date_to):
    """Return the SQL fragment and parameters for an optional date range.

    Both ends are inclusive, and either may be None for "no bound on that
    side". The fragment is made only of the fixed strings below; the dates
    themselves always travel as ? parameters.
    """
    clause = ""
    params = []
    if date_from is not None:
        clause += " AND date >= ?"
        params.append(date_from)
    if date_to is not None:
        clause += " AND date <= ?"
        params.append(date_to)
    return clause, params


def get_summary_stats(user_id, date_from=None, date_to=None):
    """Return the user's headline numbers: totals, counts and top category.

    date_from and date_to (ISO strings, inclusive) narrow it to a period.
    """
    date_clause, date_params = _date_clause(date_from, date_to)
    params = (user_id, *date_params)

    conn = get_db()
    try:
        totals = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) AS total_spent, "
            "COUNT(*) AS transaction_count, "
            "COUNT(DISTINCT category) AS category_count "
            "FROM expenses WHERE user_id = ?" + date_clause,
            params,
        ).fetchone()

        # Highest total first; a tie goes to the category that sorts first.
        top = conn.execute(
            "SELECT category, SUM(amount) AS total "
            "FROM expenses WHERE user_id = ?" + date_clause + " "
            "GROUP BY category "
            "ORDER BY total DESC, category ASC "
            "LIMIT 1",
            params,
        ).fetchone()
    finally:
        conn.close()

    return {
        "total_spent": float(totals["total_spent"]),
        "transaction_count": totals["transaction_count"],
        "category_count": totals["category_count"],
        "top_category": top["category"] if top else None,
        "top_category_total": float(top["total"]) if top else 0.0,
    }


def get_recent_transactions(user_id, limit=10, date_from=None, date_to=None):
    """Return the user's newest expenses as a list of dicts, newest first.

    date_from and date_to (ISO strings, inclusive) narrow it to a period.
    """
    date_clause, date_params = _date_clause(date_from, date_to)

    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT id, date, description, category, amount FROM expenses "
            "WHERE user_id = ?" + date_clause + " "
            "ORDER BY date DESC, id DESC LIMIT ?",
            (user_id, *date_params, limit),
        ).fetchall()
    finally:
        conn.close()

    return [
        {
            "id": row["id"],
            "date": row["date"],
            "description": row["description"],
            "category": row["category"],
            "amount": row["amount"],
        }
        for row in rows
    ]


def get_expense_by_id(expense_id, user_id):
    """Return one of the user's expenses as a dict, or None.

    None covers both an id that does not exist and an expense that belongs
    to another user, so callers cannot tell the two apart.
    """
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT id, amount, category, date, description FROM expenses "
            "WHERE id = ? AND user_id = ?",
            (expense_id, user_id),
        ).fetchone()
    finally:
        conn.close()

    if row is None:
        return None

    return {
        "id": row["id"],
        "amount": row["amount"],
        "category": row["category"],
        "date": row["date"],
        "description": row["description"],
    }


def get_category_breakdown(user_id, date_from=None, date_to=None):
    """Return the user's spending per category, largest first, with percentages.

    Each item is {"name", "total", "percent"}. The percentages are whole
    numbers that always add up to exactly 100. date_from and date_to (ISO
    strings, inclusive) narrow it to a period.
    """
    date_clause, date_params = _date_clause(date_from, date_to)

    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT category, SUM(amount) AS total FROM expenses "
            "WHERE user_id = ?" + date_clause + " "
            "GROUP BY category "
            "ORDER BY total DESC, category ASC",
            (user_id, *date_params),
        ).fetchall()
    finally:
        conn.close()

    breakdown = [
        {"name": row["category"], "total": float(row["total"]), "percent": 0}
        for row in rows
    ]

    grand_total = sum(item["total"] for item in breakdown)
    if grand_total == 0:
        # No expenses, or amounts that sum to nothing: avoid dividing by zero.
        return breakdown

    for item in breakdown:
        item["percent"] = round(item["total"] / grand_total * 100)

    # Rounding can leave the sum at 99 or 101; the largest category absorbs it.
    remainder = 100 - sum(item["percent"] for item in breakdown)
    breakdown[0]["percent"] += remainder

    return breakdown
