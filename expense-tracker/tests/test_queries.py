from datetime import date

import pytest

from database.db import get_db
from database.queries import (
    get_category_breakdown,
    get_expense_by_id,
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
        assert set(row) == {"id", "date", "description", "category", "amount"}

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


# ------------------------------------------------------------------ #
# Date filter (Step 6)                                                #
# ------------------------------------------------------------------ #

def day(n):
    """Day n of the current month as 'YYYY-MM-DD', the way seed_db() builds it."""
    return date.today().replace(day=n).isoformat()


def test_summary_stats_within_a_date_range(seed_user_id):
    stats = get_summary_stats(seed_user_id, date_from=day(5), date_to=day(16))

    assert stats == {
        "total_spent": 4099.0,
        "transaction_count": 4,
        "category_count": 4,
        "top_category": "Bills",
        "top_category_total": 1850.0,
    }


def test_summary_stats_with_only_a_start_date(seed_user_id):
    stats = get_summary_stats(seed_user_id, date_from=day(16))

    assert stats["total_spent"] == 1779.0
    assert stats["transaction_count"] == 3


def test_summary_stats_with_only_an_end_date(seed_user_id):
    stats = get_summary_stats(seed_user_id, date_to=day(3))

    assert stats["total_spent"] == 570.0
    assert stats["transaction_count"] == 2


def test_date_range_includes_both_ends(seed_user_id):
    stats = get_summary_stats(seed_user_id, date_from=day(5), date_to=day(5))
    rows = get_recent_transactions(seed_user_id, date_from=day(5), date_to=day(5))

    assert stats["transaction_count"] == 1
    assert stats["total_spent"] == 1850.0
    assert [row["description"] for row in rows] == ["Electricity bill"]


def test_recent_transactions_within_a_date_range(seed_user_id):
    rows = get_recent_transactions(seed_user_id, date_from=day(5), date_to=day(16))

    assert [row["date"] for row in rows] == [day(16), day(12), day(8), day(5)]


def test_recent_transactions_date_range_keeps_the_limit(seed_user_id):
    rows = get_recent_transactions(
        seed_user_id, limit=2, date_from=day(5), date_to=day(16)
    )

    assert [row["date"] for row in rows] == [day(16), day(12)]


def test_category_breakdown_within_a_date_range(seed_user_id):
    breakdown = get_category_breakdown(seed_user_id, date_from=day(5), date_to=day(16))

    assert [item["name"] for item in breakdown] == [
        "Bills",
        "Shopping",
        "Health",
        "Entertainment",
    ]
    assert sum(item["percent"] for item in breakdown) == 100


def test_date_range_with_no_expenses_is_empty(seed_user_id):
    period = {"date_from": "2000-01-01", "date_to": "2000-12-31"}

    assert get_summary_stats(seed_user_id, **period) == {
        "total_spent": 0.0,
        "transaction_count": 0,
        "category_count": 0,
        "top_category": None,
        "top_category_total": 0.0,
    }
    assert get_recent_transactions(seed_user_id, **period) == []
    assert get_category_breakdown(seed_user_id, **period) == []


def test_date_range_never_returns_another_users_rows(seed_user_id, empty_user_id):
    add_expense(empty_user_id, 75.0, "Food", date=day(8), description="Asha's chai")
    period = {"date_from": day(5), "date_to": day(16)}

    assert get_summary_stats(seed_user_id, **period)["total_spent"] == 4099.0
    assert get_summary_stats(empty_user_id, **period)["total_spent"] == 75.0
    assert [
        row["description"] for row in get_recent_transactions(empty_user_id, **period)
    ] == ["Asha's chai"]
    assert [
        item["name"] for item in get_category_breakdown(empty_user_id, **period)
    ] == ["Food"]


def test_queries_without_dates_are_unchanged(seed_user_id):
    no_dates = {"date_from": None, "date_to": None}

    assert get_summary_stats(seed_user_id) == get_summary_stats(seed_user_id, **no_dates)
    assert get_summary_stats(seed_user_id)["transaction_count"] == 8
    assert get_recent_transactions(seed_user_id) == get_recent_transactions(
        seed_user_id, **no_dates
    )
    assert len(get_recent_transactions(seed_user_id)) == 8
    assert get_category_breakdown(seed_user_id) == get_category_breakdown(
        seed_user_id, **no_dates
    )
    assert len(get_category_breakdown(seed_user_id)) == 7


# ------------------------------------------------------------------ #
# Date filter (Step 6): further cases from the spec                   #
# ------------------------------------------------------------------ #

def test_recent_transactions_with_only_a_start_date(seed_user_id):
    """Definition of done: only a start date filters on that side alone."""
    rows = get_recent_transactions(seed_user_id, date_from=day(16))

    assert [row["date"] for row in rows] == [day(25), day(20), day(16)]


def test_recent_transactions_with_only_an_end_date(seed_user_id):
    """Definition of done: only an end date filters on that side alone."""
    rows = get_recent_transactions(seed_user_id, date_to=day(3))

    assert [row["date"] for row in rows] == [day(3), day(1)]


def test_category_breakdown_with_only_a_start_date(seed_user_id):
    """Definition of done: only a start date filters the breakdown too."""
    breakdown = get_category_breakdown(seed_user_id, date_from=day(16))

    assert sum(item["total"] for item in breakdown) == pytest.approx(1779.0)
    assert sum(item["percent"] for item in breakdown) == 100


def test_category_breakdown_with_only_an_end_date(seed_user_id):
    """Definition of done: only an end date filters the breakdown too."""
    breakdown = get_category_breakdown(seed_user_id, date_to=day(3))

    assert sum(item["total"] for item in breakdown) == pytest.approx(570.0)
    assert sum(item["percent"] for item in breakdown) == 100


def test_category_breakdown_date_range_includes_both_ends(seed_user_id):
    """Unit tests: both ends are inclusive, day 5 to day 5 is one expense (1850.0)."""
    breakdown = get_category_breakdown(seed_user_id, date_from=day(5), date_to=day(5))

    assert len(breakdown) == 1
    assert breakdown[0]["total"] == pytest.approx(1850.0)
    assert breakdown[0]["percent"] == 100


def test_date_range_drops_rows_just_outside_and_keeps_rows_on_the_bounds(empty_user_id):
    """Query helpers: `date >= date_from` and `date <= date_to`, both inclusive."""
    add_expense(empty_user_id, 40.0, "Transport", "2026-03-09", "Day before start")
    add_expense(empty_user_id, 250.0, "Food", "2026-03-10", "On the start date")
    add_expense(empty_user_id, 899.0, "Shopping", "2026-03-20", "On the end date")
    add_expense(empty_user_id, 60.0, "Transport", "2026-03-21", "Day after end")
    period = {"date_from": "2026-03-10", "date_to": "2026-03-20"}

    stats = get_summary_stats(empty_user_id, **period)
    rows = get_recent_transactions(empty_user_id, **period)
    breakdown = get_category_breakdown(empty_user_id, **period)

    assert stats["total_spent"] == pytest.approx(1149.0)
    assert stats["transaction_count"] == 2
    assert stats["category_count"] == 2
    assert stats["top_category"] == "Shopping"
    assert [row["description"] for row in rows] == [
        "On the end date",
        "On the start date",
    ]
    assert sorted(item["name"] for item in breakdown) == ["Food", "Shopping"]


def test_recent_transactions_date_range_keeps_default_limit_of_ten(empty_user_id):
    """Rules: the history keeps its limit of 10 rows, newest first, within the range."""
    for n in range(1, 13):
        add_expense(empty_user_id, 20.0, "Food", f"2026-01-{n:02d}", f"Chai {n:02d}")
    add_expense(empty_user_id, 500.0, "Bills", "2026-02-01", "Outside the range")

    rows = get_recent_transactions(
        empty_user_id, date_from="2026-01-01", date_to="2026-01-31"
    )

    assert len(rows) == 10
    assert rows[0]["description"] == "Chai 12"
    assert rows[-1]["description"] == "Chai 03"
    dates = [row["date"] for row in rows]
    assert dates == sorted(dates, reverse=True)
    assert all("2026-01-01" <= d <= "2026-01-31" for d in dates)


def test_category_breakdown_percents_add_up_to_100_when_range_needs_rounding(
    empty_user_id,
):
    """Rules: category percentages still add up to exactly 100 within the range."""
    # Three equal thirds inside the range would round to 33 + 33 + 33 = 99.
    for category in ("Food", "Bills", "Transport"):
        add_expense(empty_user_id, 100.0, category, "2026-04-10")
    # A large expense outside the range must not take part in the percentages.
    add_expense(empty_user_id, 5000.0, "Shopping", "2026-05-10")

    breakdown = get_category_breakdown(
        empty_user_id, date_from="2026-04-01", date_to="2026-04-30"
    )

    assert sorted(item["name"] for item in breakdown) == ["Bills", "Food", "Transport"]
    assert sum(item["percent"] for item in breakdown) == 100


def test_seed_user_date_range_excludes_another_users_rows(seed_user_id, empty_user_id):
    """Unit tests: a date range never returns another user's rows."""
    add_expense(empty_user_id, 2500.0, "Travel", date=day(8), description="Asha's train")
    period = {"date_from": day(5), "date_to": day(16)}

    rows = get_recent_transactions(seed_user_id, **period)
    breakdown = get_category_breakdown(seed_user_id, **period)

    assert len(rows) == 4
    assert "Asha's train" not in [row["description"] for row in rows]
    assert "Travel" not in [item["name"] for item in breakdown]
    assert sum(item["total"] for item in breakdown) == pytest.approx(4099.0)
    assert get_summary_stats(seed_user_id, **period)["transaction_count"] == 4


# ------------------------------------------------------------------ #
# Date filter (Step 6): signatures and the range's other values       #
# ------------------------------------------------------------------ #

def test_date_arguments_follow_the_spec_signatures(seed_user_id):
    """Query helpers: (user_id, date_from, date_to) and (user_id, limit, date_from, date_to)."""
    by_keyword = {"date_from": day(5), "date_to": day(16)}

    assert get_summary_stats(seed_user_id, day(5), day(16)) == get_summary_stats(
        seed_user_id, **by_keyword
    )
    assert get_recent_transactions(
        seed_user_id, 10, day(5), day(16)
    ) == get_recent_transactions(seed_user_id, **by_keyword)
    assert get_category_breakdown(seed_user_id, day(5), day(16)) == get_category_breakdown(
        seed_user_id, **by_keyword
    )
    assert get_summary_stats(seed_user_id, day(5), day(16))["transaction_count"] == 4


def test_date_range_results_keep_raw_values(seed_user_id):
    """Rules: formatting stays in Python; the query functions keep returning raw values."""
    period = {"date_from": day(5), "date_to": day(16)}

    stats = get_summary_stats(seed_user_id, **period)
    rows = get_recent_transactions(seed_user_id, **period)
    breakdown = get_category_breakdown(seed_user_id, **period)

    assert isinstance(stats["total_spent"], float)
    assert isinstance(stats["top_category_total"], float)
    for row in rows:
        assert isinstance(row["amount"], float)
        assert row["date"] == date.fromisoformat(row["date"]).isoformat()
    for item in breakdown:
        assert isinstance(item["total"], float)
        assert isinstance(item["percent"], int)


def test_category_breakdown_totals_match_summary_within_a_date_range(seed_user_id):
    """Overview: the stats and the breakdown narrow to the same range."""
    period = {"date_from": day(5), "date_to": day(16)}

    stats = get_summary_stats(seed_user_id, **period)
    breakdown = get_category_breakdown(seed_user_id, **period)

    assert sum(item["total"] for item in breakdown) == pytest.approx(4099.0)
    assert len(breakdown) == stats["category_count"] == 4
    assert breakdown[0]["name"] == stats["top_category"] == "Bills"


@pytest.mark.parametrize(
    "period",
    [
        {"date_from": "2999-01-01"},
        {"date_to": "2000-12-31"},
    ],
)
def test_one_sided_range_with_no_expenses_is_empty(seed_user_id, period):
    """Unit tests: a range with no expenses returns zeros, None and empty lists."""
    stats = get_summary_stats(seed_user_id, **period)

    assert stats["total_spent"] == 0.0
    assert stats["transaction_count"] == 0
    assert stats["category_count"] == 0
    assert stats["top_category"] is None
    assert get_recent_transactions(seed_user_id, **period) == []
    assert get_category_breakdown(seed_user_id, **period) == []


def test_date_range_for_user_without_expenses_is_empty(empty_user_id):
    """Rules: a range with no expenses gives zeros with no division by zero."""
    period = {"date_from": day(5), "date_to": day(16)}

    assert get_summary_stats(empty_user_id, **period)["total_spent"] == 0.0
    assert get_summary_stats(empty_user_id, **period)["top_category"] is None
    assert get_recent_transactions(empty_user_id, **period) == []
    assert get_category_breakdown(empty_user_id, **period) == []


# ------------------------------------------------------------------ #
# Step 8: get_expense_by_id() and the id in get_recent_transactions() #
# ------------------------------------------------------------------ #


def stored_rows(user_id):
    """One user's expenses rows as dicts, read straight from the test database."""
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT * FROM expenses WHERE user_id = ? ORDER BY id", (user_id,)
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def stored_row(user_id, description):
    rows = [row for row in stored_rows(user_id) if row["description"] == description]
    assert len(rows) == 1
    return rows[0]


def test_expense_by_id_returns_the_five_keys_with_raw_values(seed_user_id):
    """Tests to write: get_expense_by_id() returns the five keys, raw, for the owner."""
    stored = stored_row(seed_user_id, "Electricity bill")

    expense = get_expense_by_id(stored["id"], seed_user_id)

    assert type(expense) is dict
    assert set(expense) == {"id", "amount", "category", "date", "description"}
    assert expense["id"] == stored["id"]
    assert isinstance(expense["amount"], float)
    assert expense["amount"] == pytest.approx(1850.0)
    assert expense["category"] == "Bills"
    assert expense["date"] == day(5)
    assert expense["description"] == "Electricity bill"


def test_expense_by_id_missing_description_is_none(empty_user_id):
    """Query helpers: values are raw, with None for a missing description."""
    add_expense(empty_user_id, 450.0, "Health", "2026-01-15", None)
    stored = stored_rows(empty_user_id)[0]

    expense = get_expense_by_id(stored["id"], empty_user_id)

    assert expense["description"] is None
    assert expense["date"] == "2026-01-15"
    assert expense["amount"] == pytest.approx(450.0)


def test_expense_by_id_returns_none_for_another_users_expense(
    seed_user_id, empty_user_id
):
    """Tests to write: get_expense_by_id() returns None for another user's expense."""
    stored = stored_row(seed_user_id, "Electricity bill")
    add_expense(empty_user_id, 75.0, "Food", "2026-01-15", "Asha's chai")
    ashas = stored_rows(empty_user_id)[0]

    assert get_expense_by_id(stored["id"], empty_user_id) is None
    assert get_expense_by_id(ashas["id"], seed_user_id) is None
    assert get_expense_by_id(ashas["id"], empty_user_id)["description"] == "Asha's chai"


def test_expense_by_id_returns_none_for_an_id_that_does_not_exist(seed_user_id):
    """Tests to write: get_expense_by_id() returns None for an id that does not exist."""
    assert get_expense_by_id(99999, seed_user_id) is None


def test_recent_transactions_each_id_matches_its_row(seed_user_id):
    """Tests to write: each dict from get_recent_transactions() has its row's id."""
    by_id = {row["id"]: row for row in stored_rows(seed_user_id)}

    rows = get_recent_transactions(seed_user_id)

    assert len(rows) == 8
    assert {row["id"] for row in rows} == set(by_id)
    for row in rows:
        stored = by_id[row["id"]]
        assert row["description"] == stored["description"]
        assert row["category"] == stored["category"]
        assert row["date"] == stored["date"]
        assert row["amount"] == pytest.approx(stored["amount"])


def test_recent_transactions_ids_belong_to_the_given_user_only(
    seed_user_id, empty_user_id
):
    """Query helpers: the id is added and nothing else about the query changes."""
    add_expense(empty_user_id, 75.0, "Food", "2026-01-15", "Asha's chai")
    ashas = stored_rows(empty_user_id)[0]

    assert [row["id"] for row in get_recent_transactions(empty_user_id)] == [ashas["id"]]
    assert ashas["id"] not in [row["id"] for row in get_recent_transactions(seed_user_id)]
