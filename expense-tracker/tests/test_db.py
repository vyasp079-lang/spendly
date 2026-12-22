"""Unit tests for database.db: create_expense() (Step 7), update_expense() (Step 8)
and delete_expense() (Step 9)."""

import pytest

from conftest import expense_rows
from database.db import create_expense, delete_expense, get_db, update_expense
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


# ------------------------------------------------------------------ #
# update_expense() (Step 8: Edit Expense)                             #
# ------------------------------------------------------------------ #


def seed_expense(description):
    """The one seeded expense with this description (ids are never hardcoded)."""
    rows = [row for row in expense_rows() if row["description"] == description]
    assert len(rows) == 1
    return rows[0]


def test_update_expense_returns_true_and_stores_the_new_values(seed_user_id):
    """Tests to write: returns True; new values stored; id, user_id, created_at unchanged."""
    before = seed_expense("Electricity bill")

    result = update_expense(
        before["id"], seed_user_id, 2000.0, "Food", "2026-01-15", "Diwali sweets"
    )

    assert result is True
    after = expense_by_id(before["id"])
    assert after["amount"] == pytest.approx(2000.0)
    assert after["category"] == "Food"
    assert after["date"] == "2026-01-15"
    assert after["description"] == "Diwali sweets"
    assert after["id"] == before["id"]
    assert after["user_id"] == before["user_id"] == seed_user_id
    assert after["created_at"] == before["created_at"]


def test_update_expense_without_description_stores_null(seed_user_id):
    """Tests to write: update_expense() without a description stores NULL."""
    before = seed_expense("Electricity bill")

    result = update_expense(before["id"], seed_user_id, 1850.0, "Bills", "2026-01-15")

    assert result is True
    assert expense_by_id(before["id"])["description"] is None


def test_update_expense_with_another_users_id_returns_false_and_changes_nothing(
    empty_user_id,
):
    """Tests to write: another user's id returns False and leaves the row unchanged."""
    before = seed_expense("Electricity bill")
    all_before = expense_rows()

    result = update_expense(
        before["id"], empty_user_id, 1.0, "Other", "2026-01-15", "Not mine"
    )

    assert result is False
    assert expense_by_id(before["id"]) == before
    assert expense_rows() == all_before
    assert expense_rows(empty_user_id) == []


def test_update_expense_with_unknown_id_returns_false(seed_user_id):
    """Tests to write: an id that does not exist returns False."""
    all_before = expense_rows()

    result = update_expense(
        99999, seed_user_id, 500.0, "Food", "2026-01-15", "Thali"
    )

    assert result is False
    assert expense_rows() == all_before


def test_update_expense_leaves_every_other_row_unchanged(seed_user_id, empty_user_id):
    """Tests to write: updating one expense leaves every other row unchanged."""
    other_users_id = create_expense(
        empty_user_id, 75.0, "Food", "2026-01-15", "Cutting chai"
    )
    target = seed_expense("Electricity bill")
    others_before = [row for row in expense_rows() if row["id"] != target["id"]]

    assert update_expense(
        target["id"], seed_user_id, 2000.0, "Bills", "2026-01-15", "Electricity bill"
    ) is True

    rows = expense_rows()
    assert [row for row in rows if row["id"] != target["id"]] == others_before
    assert len(rows) == len(others_before) + 1
    assert expense_by_id(other_users_id)["user_id"] == empty_user_id


def test_updated_amount_is_counted_by_summary_stats(seed_user_id):
    """Definition of done: ₹1,850.00 to ₹2,000.00 gives ₹5,299.00 over 8 transactions."""
    target = seed_expense("Electricity bill")

    update_expense(
        target["id"], seed_user_id, 2000.0, "Bills", target["date"], "Electricity bill"
    )

    stats = get_summary_stats(seed_user_id)
    assert stats["total_spent"] == pytest.approx(5299.0)
    assert stats["transaction_count"] == 8


# ------------------------------------------------------------------ #
# delete_expense() (Step 9: Delete Expense)                           #
# ------------------------------------------------------------------ #


def user_rows():
    conn = get_db()
    try:
        rows = conn.execute("SELECT * FROM users ORDER BY id").fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def test_delete_expense_returns_true_and_removes_the_row(seed_user_id):
    """Tests to write: delete_expense() returns True and the row is gone."""
    target = seed_expense("Electricity bill")

    result = delete_expense(target["id"], seed_user_id)

    assert result is True
    assert expense_by_id(target["id"]) is None
    assert len(expense_rows(seed_user_id)) == 7


def test_delete_expense_with_another_users_id_returns_false_and_keeps_the_row(
    empty_user_id,
):
    """Tests to write: another user's id returns False and leaves the row in place."""
    target = seed_expense("Electricity bill")
    all_before = expense_rows()

    result = delete_expense(target["id"], empty_user_id)

    assert result is False
    assert expense_by_id(target["id"]) == target
    assert expense_rows() == all_before


def test_delete_expense_with_unknown_id_returns_false(seed_user_id):
    """Tests to write: an id that does not exist returns False."""
    all_before = expense_rows()

    result = delete_expense(99999, seed_user_id)

    assert result is False
    assert expense_rows() == all_before


def test_delete_expense_leaves_other_rows_and_users_unchanged(
    seed_user_id, empty_user_id
):
    """Tests to write: deleting one expense leaves every other row, and users, unchanged."""
    other_users_id = create_expense(
        empty_user_id, 75.0, "Food", "2026-01-15", "Cutting chai"
    )
    target = seed_expense("Electricity bill")
    others_before = [row for row in expense_rows() if row["id"] != target["id"]]
    users_before = user_rows()

    assert delete_expense(target["id"], seed_user_id) is True

    assert expense_rows() == others_before
    assert user_rows() == users_before
    assert expense_by_id(other_users_id)["user_id"] == empty_user_id


def test_delete_expense_twice_returns_true_then_false(seed_user_id):
    """Tests to write: deleting the same expense twice returns True, then False."""
    target = seed_expense("Electricity bill")

    assert delete_expense(target["id"], seed_user_id) is True
    assert delete_expense(target["id"], seed_user_id) is False
    assert len(expense_rows(seed_user_id)) == 7


def test_deleted_expense_is_no_longer_counted_by_summary_stats(seed_user_id):
    """Definition of done: deleting ₹1,850.00 gives ₹3,299.00 over 7 transactions."""
    target = seed_expense("Electricity bill")

    delete_expense(target["id"], seed_user_id)

    stats = get_summary_stats(seed_user_id)
    assert stats["total_spent"] == pytest.approx(3299.0)
    assert stats["transaction_count"] == 7
