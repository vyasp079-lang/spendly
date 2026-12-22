"""Unit tests for database.db.create_expense() (Step 7: Add Expense)."""

import pytest

from conftest import expense_rows
from database.db import create_expense, get_db
from database.queries import get_recent_transactions, get_summary_stats


def expense_by_id(expense_id):
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT * FROM expenses WHERE id = ?", (expense_id,)
        ).fetchone()
        return dict(row) if row is not None else None
    finally:
        conn.close()


def test_create_expense_returns_new_id_and_stores_the_given_values(empty_user_id):
    """Tests to write: returns the new id and the row holds the given values."""
    new_id = create_expense(
        empty_user_id, 250.5, "Food", "2026-01-15", "Lunch at office"
    )

    assert isinstance(new_id, int)
    row = expense_by_id(new_id)
    assert row is not None
    assert row["user_id"] == empty_user_id
    assert row["amount"] == pytest.approx(250.5)
    assert row["category"] == "Food"
    assert row["date"] == "2026-01-15"
    assert row["description"] == "Lunch at office"


def test_create_expense_adds_exactly_one_row(empty_user_id):
    """Database helper: inserts one row into expenses and commits."""
    before = len(expense_rows())

    create_expense(empty_user_id, 1200.0, "Bills", "2026-01-15", "Mobile recharge")

    assert len(expense_rows()) == before + 1
    assert len(expense_rows(empty_user_id)) == 1


def test_create_expense_returns_a_different_id_for_each_row(empty_user_id):
    """Database helper: returns the new row's id."""
    first = create_expense(empty_user_id, 40.0, "Transport", "2026-01-15", "Auto fare")
    second = create_expense(empty_user_id, 60.0, "Food", "2026-01-16", "Samosa and chai")

    assert first != second
    assert expense_by_id(first)["description"] == "Auto fare"
    assert expense_by_id(second)["description"] == "Samosa and chai"


def test_create_expense_fills_in_created_at(empty_user_id):
    """Database changes: created_at is filled in by its default."""
    new_id = create_expense(empty_user_id, 99.0, "Other", "2026-01-15", "Stationery")

    assert expense_by_id(new_id)["created_at"]


def test_create_expense_without_description_stores_null(empty_user_id):
    """Tests to write: create_expense() without a description stores NULL."""
    new_id = create_expense(empty_user_id, 180.0, "Transport", "2026-01-15")

    assert expense_by_id(new_id)["description"] is None


def test_create_expense_does_not_change_another_users_rows(seed_user_id, empty_user_id):
    """Tests to write: create_expense() for one user leaves another user's rows alone."""
    seed_before = expense_rows(seed_user_id)

    new_id = create_expense(
        empty_user_id, 450.0, "Health", "2026-01-15", "Pharmacy"
    )

    assert expense_rows(seed_user_id) == seed_before
    assert len(seed_before) == 8
    assert [row["id"] for row in expense_rows(empty_user_id)] == [new_id]
    assert get_summary_stats(seed_user_id)["total_spent"] == pytest.approx(5149.0)
    assert get_summary_stats(seed_user_id)["transaction_count"] == 8


def test_new_expense_is_counted_by_summary_stats(seed_user_id):
    """Tests to write: a new expense is counted by get_summary_stats()."""
    create_expense(seed_user_id, 250.5, "Food", "2026-01-15", "Lunch at office")

    stats = get_summary_stats(seed_user_id)
    assert stats["total_spent"] == pytest.approx(5399.5)
    assert stats["transaction_count"] == 9


def test_new_expense_is_listed_by_recent_transactions(empty_user_id):
    """Tests to write: a new expense is listed by get_recent_transactions()."""
    create_expense(empty_user_id, 250.5, "Food", "2026-01-15", "Lunch at office")

    rows = get_recent_transactions(empty_user_id)

    assert len(rows) == 1
    assert rows[0]["description"] == "Lunch at office"
    assert rows[0]["category"] == "Food"
    assert rows[0]["date"] == "2026-01-15"
    assert rows[0]["amount"] == pytest.approx(250.5)


def test_new_expense_is_not_listed_or_counted_for_another_user(
    seed_user_id, empty_user_id
):
    """Tests to write: the new expense is counted and listed for that user only."""
    create_expense(seed_user_id, 250.5, "Food", "2026-01-15", "Lunch at office")

    assert get_recent_transactions(empty_user_id) == []
    assert get_summary_stats(empty_user_id)["transaction_count"] == 0
