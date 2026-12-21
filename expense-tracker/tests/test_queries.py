import pytest

from database.db import get_db
from database.queries import (
    get_category_breakdown,
    get_recent_transactions,
    get_summary_stats,
    get_user_by_id,
)


def add_expense(user_id, amount, category, date="2026-01-15", description="Test"):
    """Insert one expense row straight into the test database."""
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO expenses (user_id, amount, category, date, description) "
            "VALUES (?, ?, ?, ?, ?)",
            (user_id, amount, category, date, description),
        )
        conn.commit()
    finally:
        conn.close()


# ------------------------------------------------------------------ #
# get_user_by_id                                                      #
# ------------------------------------------------------------------ #

def test_user_by_id_for_seed_user(seed_user_id):
    user = get_user_by_id(seed_user_id)

    assert set(user) == {"name", "email", "initials", "member_since"}
    assert user["name"] == "Demo User"
    assert user["email"] == "demo@spendly.com"
    assert user["initials"] == "DU"


def test_user_by_id_member_since_is_month_and_year(seed_user_id):
    conn = get_db()
    try:
        conn.execute(
            "UPDATE users SET created_at = ? WHERE id = ?",
            ("2026-12-05 09:30:00", seed_user_id),
        )
        conn.commit()
    finally:
        conn.close()

    assert get_user_by_id(seed_user_id)["member_since"] == "December 2026"


def test_user_by_id_initials_use_first_two_words(empty_user_id):
    conn = get_db()
    try:
        conn.execute(
            "UPDATE users SET name = ? WHERE id = ?",
            ("asha kumari rao", empty_user_id),
        )
        conn.commit()
    finally:
        conn.close()

    assert get_user_by_id(empty_user_id)["initials"] == "AK"


def test_user_by_id_unknown_id_returns_none():
    assert get_user_by_id(9999) is None


# ------------------------------------------------------------------ #
# get_summary_stats                                                 #
# ------------------------------------------------------------------ #

def test_summary_stats_for_seed_user(seed_user_id):
    stats = get_summary_stats(seed_user_id)

    assert set(stats) == {
        "total_spent",
        "transaction_count",
        "category_count",
        "top_category",
        "top_category_total",
    }
    assert stats["total_spent"] == pytest.approx(5149.0)
    assert stats["transaction_count"] == 8
    assert stats["category_count"] == 7
    assert stats["top_category"] == "Bills"
    assert stats["top_category_total"] == pytest.approx(1850.0)


def test_summary_stats_for_user_with_no_expenses(empty_user_id):
    stats = get_summary_stats(empty_user_id)

    assert stats["total_spent"] == pytest.approx(0.0)
    assert isinstance(stats["total_spent"], float)
    assert stats["transaction_count"] == 0
    assert stats["category_count"] == 0
    assert stats["top_category"] is None
    assert stats["top_category_total"] == pytest.approx(0.0)
    assert isinstance(stats["top_category_total"], float)


def test_summary_stats_only_count_the_given_user(seed_user_id, empty_user_id):
    add_expense(empty_user_id, 9999.0, "Shopping")

    other = get_summary_stats(empty_user_id)
    assert other["total_spent"] == pytest.approx(9999.0)
    assert other["transaction_count"] == 1
    assert other["category_count"] == 1
    assert other["top_category"] == "Shopping"
    assert other["top_category_total"] == pytest.approx(9999.0)

    # The demo user's numbers are unchanged by the other user's expense.
    seed = get_summary_stats(seed_user_id)
    assert seed["total_spent"] == pytest.approx(5149.0)
    assert seed["transaction_count"] == 8
    assert seed["category_count"] == 7
    assert seed["top_category"] == "Bills"
    assert seed["top_category_total"] == pytest.approx(1850.0)


def test_summary_stats_top_category_tie_is_alphabetical(empty_user_id):
    # Inserted in reverse alphabetical order, so insertion order can't win.
    add_expense(empty_user_id, 500.0, "Transport")
    add_expense(empty_user_id, 300.0, "Food")
    add_expense(empty_user_id, 200.0, "Food")
    add_expense(empty_user_id, 500.0, "Bills")

    stats = get_summary_stats(empty_user_id)

    assert stats["top_category"] == "Bills"
    assert stats["top_category_total"] == pytest.approx(500.0)
    assert stats["category_count"] == 3


# ------------------------------------------------------------------ #
# get_recent_transactions                                           #
# ------------------------------------------------------------------ #

def test_recent_transactions_newest_first(seed_user_id):
    rows = get_recent_transactions(seed_user_id)

    assert len(rows) == 8
    dates = [row["date"] for row in rows]
    assert dates == sorted(dates, reverse=True)
    assert rows[0]["description"] == "Gift wrapping"
    assert rows[-1]["description"] == "Weekly groceries"


def test_recent_transactions_row_shape(seed_user_id):
    rows = get_recent_transactions(seed_user_id)

    for row in rows:
        assert type(row) is dict
        assert set(row) == {"date", "description", "category", "amount"}

    newest = rows[0]
    assert newest["category"] == "Other"
    assert newest["amount"] == 200.0
    assert isinstance(newest["amount"], float)
    assert len(newest["date"]) == 10  # raw ISO string, YYYY-MM-DD


def test_recent_transactions_only_own_rows(seed_user_id, empty_user_id):
    add_expense(empty_user_id, 99.0, "Food", "2099-01-01", "Asha's chai")

    own = get_recent_transactions(empty_user_id)
    assert len(own) == 1
    assert own[0]["description"] == "Asha's chai"

    seed_rows = get_recent_transactions(seed_user_id)
    assert len(seed_rows) == 8
    assert "Asha's chai" not in [row["description"] for row in seed_rows]


def test_recent_transactions_empty_for_user_without_expenses(empty_user_id):
    assert get_recent_transactions(empty_user_id) == []


def test_recent_transactions_respects_limit(seed_user_id):
    rows = get_recent_transactions(seed_user_id, limit=3)

    assert [row["description"] for row in rows] == [
        "Gift wrapping",
        "Dinner with friends",
        "New kurta",
    ]


def test_recent_transactions_default_limit_is_ten(empty_user_id):
    for n in range(1, 13):
        add_expense(empty_user_id, 10.0, "Other", f"2026-01-{n:02d}", f"Item {n}")

    rows = get_recent_transactions(empty_user_id)

    assert len(rows) == 10
    assert rows[0]["description"] == "Item 12"
    assert rows[-1]["description"] == "Item 3"


def test_recent_transactions_same_date_newest_id_first(empty_user_id):
    add_expense(empty_user_id, 10.0, "Food", "2026-01-15", "First added")
    add_expense(empty_user_id, 20.0, "Food", "2026-01-15", "Second added")

    rows = get_recent_transactions(empty_user_id)

    assert [row["description"] for row in rows] == ["Second added", "First added"]


def test_recent_transactions_missing_description_is_none(empty_user_id):
    add_expense(empty_user_id, 50.0, "Other", "2026-01-15", None)

    rows = get_recent_transactions(empty_user_id)

    assert rows[0]["description"] is None


# ------------------------------------------------------------------ #
# get_category_breakdown                                            #
# ------------------------------------------------------------------ #

def test_category_breakdown_for_seed_user(seed_user_id):
    breakdown = get_category_breakdown(seed_user_id)

    expected = [
        ("Bills", 1850.0, 36),
        ("Shopping", 1299.0, 25),
        ("Food", 730.0, 14),
        ("Health", 600.0, 12),
        ("Entertainment", 350.0, 7),
        ("Other", 200.0, 4),
        ("Transport", 120.0, 2),
    ]
    assert len(breakdown) == 7
    for item, (name, total, percent) in zip(breakdown, expected):
        assert set(item.keys()) == {"name", "total", "percent"}
        assert item["name"] == name
        assert item["total"] == pytest.approx(total)
        assert item["percent"] == percent


def test_category_breakdown_is_ordered_by_total_descending(seed_user_id):
    totals = [item["total"] for item in get_category_breakdown(seed_user_id)]
    assert totals == sorted(totals, reverse=True)


def test_category_breakdown_percents_add_up_to_100(seed_user_id):
    breakdown = get_category_breakdown(seed_user_id)
    assert sum(item["percent"] for item in breakdown) == 100


def test_category_breakdown_adds_shortfall_to_largest_category(empty_user_id):
    # Three equal thirds round to 33 + 33 + 33 = 99.
    for category in ("Food", "Bills", "Transport"):
        add_expense(empty_user_id, 100.0, category)

    breakdown = get_category_breakdown(empty_user_id)

    # Equal totals, so ties are ordered by name.
    assert [item["name"] for item in breakdown] == ["Bills", "Food", "Transport"]
    assert [item["percent"] for item in breakdown] == [34, 33, 33]
    assert sum(item["percent"] for item in breakdown) == 100


def test_category_breakdown_takes_excess_from_largest_category(empty_user_id):
    # 37.6 + 20.8 + 20.8 + 20.8 rounds to 38 + 21 + 21 + 21 = 101.
    add_expense(empty_user_id, 376.0, "Bills")
    for category in ("Food", "Health", "Transport"):
        add_expense(empty_user_id, 208.0, category)

    breakdown = get_category_breakdown(empty_user_id)

    assert [item["name"] for item in breakdown] == [
        "Bills", "Food", "Health", "Transport",
    ]
    assert [item["percent"] for item in breakdown] == [37, 21, 21, 21]
    assert sum(item["percent"] for item in breakdown) == 100


def test_category_breakdown_sums_expenses_within_a_category(empty_user_id):
    add_expense(empty_user_id, 150.0, "Food")
    add_expense(empty_user_id, 50.5, "Food")

    breakdown = get_category_breakdown(empty_user_id)

    assert len(breakdown) == 1
    assert breakdown[0]["name"] == "Food"
    assert breakdown[0]["total"] == pytest.approx(200.5)
    assert breakdown[0]["percent"] == 100


def test_category_breakdown_is_empty_for_user_without_expenses(empty_user_id):
    assert get_category_breakdown(empty_user_id) == []


def test_category_breakdown_zero_total_gives_zero_percents(empty_user_id):
    add_expense(empty_user_id, 0.0, "Food")

    breakdown = get_category_breakdown(empty_user_id)

    assert [item["percent"] for item in breakdown] == [0]


def test_category_breakdown_only_counts_the_given_user(seed_user_id, empty_user_id):
    add_expense(empty_user_id, 999.0, "Travel")

    seed_breakdown = get_category_breakdown(seed_user_id)
    other_breakdown = get_category_breakdown(empty_user_id)

    assert "Travel" not in [item["name"] for item in seed_breakdown]
    assert sum(item["total"] for item in seed_breakdown) == pytest.approx(5149.0)
    assert len(other_breakdown) == 1
    assert other_breakdown[0]["name"] == "Travel"
    assert other_breakdown[0]["total"] == pytest.approx(999.0)
    assert other_breakdown[0]["percent"] == 100
