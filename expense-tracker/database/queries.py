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


def get_summary_stats(user_id):
    """Return the user's headline numbers: totals, counts and top category."""
    conn = get_db()
    try:
        totals = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) AS total_spent, "
            "COUNT(*) AS transaction_count, "
            "COUNT(DISTINCT category) AS category_count "
            "FROM expenses WHERE user_id = ?",
            (user_id,),
        ).fetchone()

        # Highest total first; a tie goes to the category that sorts first.
        top = conn.execute(
            "SELECT category, SUM(amount) AS total "
            "FROM expenses WHERE user_id = ? "
            "GROUP BY category "
            "ORDER BY total DESC, category ASC "
            "LIMIT 1",
            (user_id,),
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


def get_recent_transactions(user_id, limit=10):
    """Return the user's newest expenses as a list of dicts, newest first."""
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT date, description, category, amount FROM expenses "
            "WHERE user_id = ? ORDER BY date DESC, id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    finally:
        conn.close()

    return [
        {
            "date": row["date"],
            "description": row["description"],
            "category": row["category"],
            "amount": row["amount"],
        }
        for row in rows
    ]


def get_category_breakdown(user_id):
    """Return the user's spending per category, largest first, with percentages.

    Each item is {"name", "total", "percent"}. The percentages are whole
    numbers that always add up to exactly 100.
    """
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT category, SUM(amount) AS total FROM expenses "
            "WHERE user_id = ? GROUP BY category "
            "ORDER BY total DESC, category ASC",
            (user_id,),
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
