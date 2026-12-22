from datetime import date

from conftest import expense_rows, login, login_new_user, profile_html
from database.db import get_db


def test_profile_redirects_to_login_when_signed_out(client):
    response = client.get("/profile")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_profile_returns_200_when_signed_in(client):
    login(client)

    assert client.get("/profile").status_code == 200


def test_profile_shows_own_name_and_email(client):
    login_new_user(client)

    html = profile_html(client)

    assert '<h2 class="profile-name">Asha Rao</h2>' in html
    assert "asha@example.com" in html
    assert '<div class="profile-avatar" aria-hidden="true">AR</div>' in html
    assert "demo@spendly.com" not in html


def test_profile_shows_seed_user_stats(client):
    login(client)

    html = profile_html(client)

    assert '<p class="profile-stat-value">₹5,149.00</p>' in html
    assert '<p class="profile-stat-value">8</p>' in html
    assert "Across 7 categories" in html
    assert '<p class="profile-stat-value">Bills</p>' in html
    assert "₹1,850.00 spent" in html


def test_profile_table_shows_eight_rows_for_seed_user(client):
    login(client)

    html = profile_html(client)

    assert html.count('<span class="profile-badge ') == 8
    # Newest first: the day-25 expense is listed before the day-1 expense.
    assert html.index("Gift wrapping") < html.index("Weekly groceries")
    assert "No expenses yet." not in html


def test_profile_breakdown_shows_seven_categories(client):
    login(client)

    html = profile_html(client)

    assert html.count('class="profile-breakdown-row"') == 7
    assert "₹1,850.00 · 36%" in html
    assert "₹120.00 · 2%" in html


def test_profile_for_new_user_is_empty(client):
    login_new_user(client)

    html = profile_html(client)

    assert '<p class="profile-stat-value">₹0.00</p>' in html
    assert '<p class="profile-stat-value">0</p>' in html
    assert '<p class="profile-stat-value">—</p>' in html
    assert html.count('<span class="profile-badge ') == 0
    assert html.count('class="profile-breakdown-row"') == 0
    assert "No expenses yet." in html


def test_profile_never_shows_another_users_expenses(client):
    user_id = login_new_user(client)
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO expenses (user_id, amount, category, date, description) "
            "VALUES (?, ?, ?, ?, ?)",
            (user_id, 75.0, "Food", "2026-01-15", "Asha's chai"),
        )
        conn.commit()
    finally:
        conn.close()

    html = profile_html(client)

    assert "Asha&#39;s chai" in html
    assert '<p class="profile-stat-value">₹75.00</p>' in html
    for seeded in ("Weekly groceries", "Electricity bill", "New kurta", "Gift wrapping"):
        assert seeded not in html

    # And the demo user does not see the new user's expense.
    client.get("/logout")
    login(client)
    assert "Asha&#39;s chai" not in profile_html(client)


def test_profile_with_deleted_user_redirects_to_login(client):
    with client.session_transaction() as session:
        session["user_id"] = 9999
        session["user_name"] = "Ghost"

    response = client.get("/profile")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")
    with client.session_transaction() as session:
        assert "user_id" not in session


# ------------------------------------------------------------------ #
# Date filter (Step 6)                                                #
# ------------------------------------------------------------------ #

def day(n):
    """Day n of the current month as 'YYYY-MM-DD', the way seed_db() builds it."""
    return date.today().replace(day=n).isoformat()


def filtered_html(client, **params):
    response = client.get("/profile", query_string=params)
    assert response.status_code == 200
    return response.get_data(as_text=True)


def test_filtered_profile_redirects_to_login_when_signed_out(client):
    response = client.get(
        "/profile", query_string={"date_from": day(5), "date_to": day(16)}
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_profile_filter_narrows_the_page(client):
    login(client)

    html = filtered_html(client, date_from=day(5), date_to=day(16))

    assert '<p class="profile-stat-value">₹4,099.00</p>' in html
    assert '<p class="profile-stat-value">4</p>' in html
    assert "Across 4 categories" in html
    assert '<p class="profile-stat-value">Bills</p>' in html
    assert html.count('<span class="profile-badge ') == 4
    assert html.count('class="profile-breakdown-row"') == 4
    assert "Weekly groceries" not in html
    assert "Gift wrapping" not in html


def test_profile_filter_names_the_period(client):
    login(client)

    both = filtered_html(client, date_from="2026-01-05", date_to="2026-01-16")
    only_from = filtered_html(client, date_from="2026-01-05")
    only_to = filtered_html(client, date_to="2026-01-16")

    assert "5 Jan 2026 – 16 Jan 2026" in both
    assert "From 5 Jan 2026" in only_from
    assert "Up to 16 Jan 2026" in only_to
    assert "All time" in profile_html(client)


def test_profile_filter_with_one_bound(client):
    login(client)

    assert '<p class="profile-stat-value">₹1,779.00</p>' in filtered_html(
        client, date_from=day(16)
    )
    assert '<p class="profile-stat-value">₹570.00</p>' in filtered_html(
        client, date_to=day(3)
    )


def test_profile_filter_inputs_are_prefilled(client):
    login(client)

    html = filtered_html(client, date_from=day(5), date_to=day(16))

    assert f'name="date_from" value="{day(5)}"' in html
    assert f'name="date_to" value="{day(16)}"' in html


def test_profile_clear_link_only_shows_with_a_filter(client):
    login(client)

    assert "profile-filter-clear" not in profile_html(client)
    assert "profile-filter-clear" in filtered_html(client, date_from=day(5))


def test_profile_filter_with_no_matching_expenses(client):
    login(client)

    html = filtered_html(client, date_from="2000-01-01", date_to="2000-12-31")

    assert '<p class="profile-stat-value">₹0.00</p>' in html
    assert '<p class="profile-stat-value">0</p>' in html
    assert '<p class="profile-stat-value">—</p>' in html
    assert "No expenses in this period." in html
    assert "Nothing to break down in this period." in html
    assert "No expenses yet." not in html


def test_profile_filter_with_an_invalid_date(client):
    login(client)

    html = filtered_html(client, date_from="not-a-date", date_to=day(16))

    assert "Please enter valid dates." in html
    assert '<p class="profile-stat-value">₹5,149.00</p>' in html
    assert "All time" in html
    # The valid date stays in its input; the invalid one is dropped.
    assert f'name="date_to" value="{day(16)}"' in html
    assert 'name="date_from" value=""' in html
    assert "profile-filter-clear" not in html


def test_profile_filter_with_start_after_end(client):
    login(client)

    html = filtered_html(client, date_from=day(16), date_to=day(5))

    assert "The start date must be on or before the end date." in html
    assert '<p class="profile-stat-value">₹5,149.00</p>' in html
    assert html.count('<span class="profile-badge ') == 8


def test_profile_filter_with_empty_parameters_is_no_filter(client):
    login(client)

    html = filtered_html(client, date_from="", date_to="")

    assert '<p class="profile-stat-value">₹5,149.00</p>' in html
    assert "All time" in html
    assert "profile-filter-clear" not in html
    assert "Please enter valid dates." not in html


# ------------------------------------------------------------------ #
# Date filter (Step 6): further cases from the spec                   #
# ------------------------------------------------------------------ #

import re  # noqa: E402

import pytest  # noqa: E402

from app import parse_date_filter  # noqa: E402


def add_expense(user_id, amount, category, on, description):
    """Insert one expense row straight into the test database."""
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO expenses (user_id, amount, category, date, description) "
            "VALUES (?, ?, ?, ?, ?)",
            (user_id, amount, category, on, description),
        )
        conn.commit()
    finally:
        conn.close()


def clear_links(html):
    """Every <a ...>Clear</a> tag in the page."""
    return re.findall(r"<a\b[^>]*>\s*Clear\s*</a>", html)


def test_profile_shows_from_and_to_date_fields_and_apply_button(client):
    """Definition of done: a "From" date field, a "To" date field and "Apply"."""
    login(client)

    html = profile_html(client)

    for name in ("date_from", "date_to"):
        tag = re.search(rf'<input\b[^>]*name="{name}"[^>]*>', html)
        assert tag is not None
        assert 'type="date"' in tag.group(0)
    assert re.search(r"<label\b[^>]*>\s*From\s*</label>", html)
    assert re.search(r"<label\b[^>]*>\s*To\s*</label>", html)
    assert re.search(r"<button\b[^>]*>\s*Apply\s*</button>", html)


def test_profile_filter_form_is_a_get_form_to_profile(client):
    """Templates: the filter is a plain GET form that submits to /profile."""
    login(client)

    html = profile_html(client)

    forms = [
        tag for tag in re.findall(r"<form\b[^>]*>", html) if 'action="/profile"' in tag
    ]
    assert len(forms) == 1
    assert 'method="get"' in forms[0].lower()


def test_profile_clear_link_goes_to_profile_without_a_query_string(client):
    """Definition of done: "Clear" returns to /profile with no query string."""
    login(client)

    links = clear_links(filtered_html(client, date_from=day(5), date_to=day(16)))

    assert len(links) == 1
    assert 'href="/profile"' in links[0]


def test_profile_has_no_clear_link_without_a_filter(client):
    """Definition of done: "Clear" is hidden when no filter is active."""
    login(client)

    assert clear_links(profile_html(client)) == []


def test_profile_filter_includes_expenses_on_the_start_and_end_dates(client):
    """Definition of done: expenses dated exactly on the start or end date count."""
    login(client)

    html = filtered_html(client, date_from=day(5), date_to=day(5))

    assert '<p class="profile-stat-value">₹1,850.00</p>' in html
    assert '<p class="profile-stat-value">1</p>' in html
    assert html.count('<span class="profile-badge ') == 1
    assert html.count('class="profile-breakdown-row"') == 1
    assert "The start date must be on or before the end date." not in html


def test_profile_filter_percentages_add_up_to_100(client):
    """Definition of done: category percentages add up to 100 % in a filtered view."""
    login(client)

    html = filtered_html(client, date_from=day(5), date_to=day(16))

    percents = [int(p) for p in re.findall(r"· (\d+)%", html)]
    assert len(percents) == 4
    assert sum(percents) == 100


def test_profile_filter_with_one_empty_parameter_bounds_the_other_side_only(client):
    """Rules: an empty value means "no bound on that side"."""
    login(client)

    html = filtered_html(client, date_from="", date_to=day(16))

    # Days 1 and 3 (₹570) plus days 5 to 16 (₹4,099).
    assert '<p class="profile-stat-value">₹4,669.00</p>' in html
    assert '<p class="profile-stat-value">6</p>' in html
    assert html.count('<span class="profile-badge ') == 6
    assert "Please enter valid dates." not in html


def test_profile_filter_one_bound_narrows_table_and_breakdown(client):
    """Definition of done: only a start date, or only an end date, filters that side."""
    login(client)

    only_from = filtered_html(client, date_from=day(16))
    only_to = filtered_html(client, date_to=day(3))

    assert '<p class="profile-stat-value">3</p>' in only_from
    assert only_from.count('<span class="profile-badge ') == 3
    assert "Weekly groceries" not in only_from
    assert '<p class="profile-stat-value">2</p>' in only_to
    assert only_to.count('<span class="profile-badge ') == 2
    assert "Gift wrapping" not in only_to


def test_profile_filter_with_one_bound_and_no_matches_uses_period_wording(client):
    """Templates: an active filter with nothing matching uses "in this period"."""
    login(client)

    html = filtered_html(client, date_to="2000-12-31")

    assert '<p class="profile-stat-value">₹0.00</p>' in html
    assert '<p class="profile-stat-value">0</p>' in html
    assert '<p class="profile-stat-value">—</p>' in html
    assert "No expenses in this period." in html
    assert "Nothing to break down in this period." in html
    assert "Nothing to break down yet." not in html


def test_profile_filter_is_not_remembered_between_requests(client):
    """Overview: the filter travels in the query string; nothing is stored."""
    login(client)
    params = {"date_from": day(5), "date_to": day(16)}

    first = filtered_html(client, **params)
    reloaded = filtered_html(client, **params)
    plain = profile_html(client)

    assert '<p class="profile-stat-value">₹4,099.00</p>' in first
    assert '<p class="profile-stat-value">₹4,099.00</p>' in reloaded
    assert reloaded.count('<span class="profile-badge ') == 4
    assert '<p class="profile-stat-value">₹5,149.00</p>' in plain
    assert "All time" in plain
    assert plain.count('<span class="profile-badge ') == 8


@pytest.mark.parametrize("bad", ["abc", "2026-13-01", "2026-02-30", "16/12/2026"])
@pytest.mark.parametrize("field", ["date_from", "date_to"])
def test_profile_filter_rejects_values_that_are_not_dates(client, field, bad):
    """Rules: a value date.fromisoformat() rejects gives "Please enter valid dates."."""
    login(client)

    html = filtered_html(client, **{field: bad})

    assert "Please enter valid dates." in html
    assert '<p class="profile-stat-value">₹5,149.00</p>' in html
    assert '<p class="profile-stat-value">8</p>' in html
    assert html.count('<span class="profile-badge ') == 8
    assert html.count('class="profile-breakdown-row"') == 7


def test_profile_filter_invalid_end_date_keeps_valid_start_date_in_input(client):
    """Rules: on error the inputs keep what the user typed where it is a valid date."""
    login(client)

    html = filtered_html(client, date_from=day(5), date_to="abc")

    assert "Please enter valid dates." in html
    assert f'name="date_from" value="{day(5)}"' in html
    assert 'value="abc"' not in html
    assert '<p class="profile-stat-value">₹5,149.00</p>' in html


def test_profile_filter_start_after_end_keeps_both_dates_in_inputs(client):
    """Rules: on error the inputs keep what the user typed where it is a valid date."""
    login(client)

    html = filtered_html(client, date_from=day(16), date_to=day(5))

    assert "The start date must be on or before the end date." in html
    assert f'name="date_from" value="{day(16)}"' in html
    assert f'name="date_to" value="{day(5)}"' in html
    assert html.count('class="profile-breakdown-row"') == 7


def test_profile_shows_no_filter_error_for_a_valid_range(client):
    """Templates: the validation error is shown only when there is one."""
    login(client)

    html = filtered_html(client, date_from=day(5), date_to=day(16))

    assert "Please enter valid dates." not in html
    assert "The start date must be on or before the end date." not in html


def test_profile_filter_never_shows_another_users_expenses(client):
    """Rules: the date filter narrows a user's own rows and never widens them."""
    user_id = login_new_user(client)
    add_expense(user_id, 75.0, "Food", day(8), "Asha's chai")

    html = filtered_html(client, date_from=day(5), date_to=day(16))

    assert "Asha&#39;s chai" in html
    assert '<p class="profile-stat-value">₹75.00</p>' in html
    assert html.count('<span class="profile-badge ') == 1
    for seeded in ("Electricity bill", "New kurta"):
        assert seeded not in html

    # And the demo user's filtered view does not include the new user's row.
    client.get("/logout")
    login(client)
    demo = filtered_html(client, date_from=day(5), date_to=day(16))
    assert "Asha&#39;s chai" not in demo
    assert '<p class="profile-stat-value">₹4,099.00</p>' in demo


def test_profile_filter_for_user_without_expenses_uses_period_wording(client):
    """Definition of done: an empty range shows ₹0.00, 0, "—" and no error page."""
    login_new_user(client)

    html = filtered_html(client, date_from=day(5), date_to=day(16))

    assert '<p class="profile-stat-value">₹0.00</p>' in html
    assert '<p class="profile-stat-value">0</p>' in html
    assert '<p class="profile-stat-value">—</p>' in html
    assert "No expenses in this period." in html
    assert "Nothing to break down in this period." in html


def test_profile_filter_table_keeps_limit_of_ten_rows(client):
    """Rules: the history keeps its limit of 10 rows, newest first, within the range."""
    user_id = login_new_user(client)
    for n in range(1, 13):
        add_expense(user_id, 20.0, "Food", f"2026-01-{n:02d}", f"Chai {n:02d}")
    add_expense(user_id, 500.0, "Bills", "2026-02-01", "February rent share")

    html = filtered_html(client, date_from="2026-01-01", date_to="2026-01-31")

    assert html.count('<span class="profile-badge ') == 10
    assert '<p class="profile-stat-value">₹240.00</p>' in html
    assert "Chai 12" in html
    assert "Chai 03" in html
    assert "Chai 02" not in html
    assert "February rent share" not in html
    assert html.index("Chai 12") < html.index("Chai 03")


def test_filtered_profile_with_one_parameter_redirects_when_signed_out(client):
    """Routes: the filtered page is for signed-in users only."""
    response = client.get("/profile", query_string={"date_from": day(5)})

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


# parse_date_filter(date_from, date_to) -> (date_from, date_to, error)

def test_parse_date_filter_accepts_a_valid_range():
    """Rules: the helper returns the two cleaned values and no error."""
    assert parse_date_filter("2026-12-05", "2026-12-16") == (
        "2026-12-05",
        "2026-12-16",
        None,
    )


def test_parse_date_filter_accepts_the_same_day_for_both_ends():
    """Rules: only a start date later than the end date is an error."""
    assert parse_date_filter("2026-12-05", "2026-12-05")[2] is None


@pytest.mark.parametrize(
    "date_from, date_to",
    [(None, None), ("", ""), ("2026-12-05", None), ("", "2026-12-16")],
)
def test_parse_date_filter_treats_empty_or_missing_as_no_bound(date_from, date_to):
    """Rules: an empty or missing value means "no bound on that side"."""
    cleaned_from, cleaned_to, error = parse_date_filter(date_from, date_to)

    assert error is None
    assert not cleaned_from if not date_from else cleaned_from == date_from
    assert not cleaned_to if not date_to else cleaned_to == date_to


@pytest.mark.parametrize(
    "date_from, date_to",
    [
        ("abc", None),
        (None, "abc"),
        ("2026-02-30", "2026-03-05"),
        ("2026-12-05", "16/12/2026"),
    ],
)
def test_parse_date_filter_rejects_invalid_dates(date_from, date_to):
    """Rules: a value date.fromisoformat() rejects gives "Please enter valid dates."."""
    assert parse_date_filter(date_from, date_to)[2] == "Please enter valid dates."


def test_parse_date_filter_rejects_start_after_end():
    """Rules: date_from later than date_to gives the start/end error."""
    assert (
        parse_date_filter("2026-12-16", "2026-12-05")[2]
        == "The start date must be on or before the end date."
    )


# ------------------------------------------------------------------ #
# Date filter (Step 6): placement, labels and error handling          #
# ------------------------------------------------------------------ #

FILTER_ERRORS = (
    "Please enter valid dates.",
    "The start date must be on or before the end date.",
)


def filter_form_index(html):
    """Position of the filter form's opening tag in the page."""
    match = re.search(r'<form\b[^>]*action="/profile"[^>]*>', html)
    assert match is not None
    return match.start()


def test_profile_without_a_filter_shows_no_filter_error(client):
    """Definition of done: /profile with no query string behaves as before."""
    login(client)

    html = profile_html(client)

    for message in FILTER_ERRORS:
        assert message not in html


def test_profile_filter_form_sits_between_user_card_and_stat_tiles(client):
    """Templates: the filter form goes between the user card and the stat tiles."""
    login(client)

    html = profile_html(client)

    assert (
        html.index("demo@spendly.com")
        < filter_form_index(html)
        < html.index('<p class="profile-stat-value">')
    )


@pytest.mark.parametrize(
    "name, text", [("date_from", "From"), ("date_to", "To")]
)
def test_profile_filter_labels_belong_to_their_date_inputs(client, name, text):
    """Templates: each date input has a visible <label>."""
    login(client)

    html = profile_html(client)

    tag = re.search(rf'<input\b[^>]*name="{name}"[^>]*>', html).group(0)
    input_id = re.search(r'\bid="([^"]+)"', tag)
    assert input_id is not None
    label = re.search(
        rf'<label\b[^>]*for="{re.escape(input_id.group(1))}"[^>]*>\s*(.*?)\s*</label>',
        html,
        re.S,
    )
    assert label is not None
    assert label.group(1) == text


@pytest.mark.parametrize(
    "params, message",
    [
        ({"date_from": "abc"}, FILTER_ERRORS[0]),
        ({"date_from": "D16", "date_to": "D5"}, FILTER_ERRORS[1]),
    ],
)
def test_profile_filter_error_is_shown_above_the_form(client, params, message):
    """Templates: show the validation error above the form when there is one."""
    login(client)
    params = {
        key: day(int(value[1:])) if value.startswith("D") else value
        for key, value in params.items()
    }

    html = filtered_html(client, **params)

    assert html.count(message) == 1
    assert html.index("demo@spendly.com") < html.index(message) < filter_form_index(html)


def test_profile_filter_with_both_dates_invalid_shows_all_time_data(client):
    """Rules: an invalid date gives the error, HTTP 200 and the unfiltered data."""
    login(client)

    html = filtered_html(client, date_from="abc", date_to="xyz")

    assert "Please enter valid dates." in html
    assert '<p class="profile-stat-value">₹5,149.00</p>' in html
    assert '<p class="profile-stat-value">8</p>' in html
    assert '<p class="profile-stat-value">Bills</p>' in html
    assert html.count('<span class="profile-badge ') == 8
    assert html.count('class="profile-breakdown-row"') == 7


def test_profile_filter_does_not_echo_an_invalid_value(client):
    """Rules: on error the inputs keep what the user typed only where it is a valid date."""
    login(client)
    typed = '"><script>alert(1)</script>'

    html = filtered_html(client, date_from=typed)

    assert "Please enter valid dates." in html
    assert "<script>alert(1)</script>" not in html
    assert "alert(1)" not in html


def test_profile_filter_start_after_end_shows_all_time_stats(client):
    """Definition of done: a start date after the end date shows the unfiltered data."""
    login(client)

    html = filtered_html(client, date_from=day(16), date_to=day(5))

    assert '<p class="profile-stat-value">8</p>' in html
    assert "Across 7 categories" in html
    assert '<p class="profile-stat-value">Bills</p>' in html
    assert '<p class="profile-stat-value">₹4,099.00</p>' not in html
    assert "No expenses in this period." not in html


@pytest.mark.parametrize(
    "params",
    [
        {"date_from": "abc"},
        {"date_from": "2026-12-16", "date_to": "2026-12-05"},
    ],
)
def test_profile_filter_error_for_user_without_expenses_does_not_crash(client, params):
    """Rules: on error the page still returns 200 and shows the unfiltered data."""
    login_new_user(client)

    html = filtered_html(client, **params)

    assert '<p class="profile-stat-value">₹0.00</p>' in html
    assert '<p class="profile-stat-value">0</p>' in html
    assert '<p class="profile-stat-value">—</p>' in html
    assert html.count('<span class="profile-badge ') == 0


@pytest.mark.parametrize(
    "params",
    [
        {"date_from": "abc"},
        {"date_from": "2026-12-16", "date_to": "2026-12-05"},
        {"date_from": "", "date_to": ""},
    ],
)
def test_profile_with_bad_or_empty_filter_redirects_when_signed_out(client, params):
    """Routes: /profile is logged-in only, whatever the query string holds."""
    response = client.get("/profile", query_string=params)

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_profile_filter_note_replaces_all_time(client):
    """Definition of done: the note under "Total spent" names the chosen period."""
    login(client)

    html = filtered_html(client, date_from="2026-12-05", date_to="2026-12-16")

    assert "5 Dec 2026 – 16 Dec 2026" in html
    assert "All time" not in html


def test_profile_filter_with_only_a_start_date_and_no_matches(client):
    """Definition of done: only a start date filters on that side alone."""
    login(client)

    html = filtered_html(client, date_from="2999-01-01")

    assert "From 1 Jan 2999" in html
    assert '<p class="profile-stat-value">₹0.00</p>' in html
    assert '<p class="profile-stat-value">0</p>' in html
    assert "No expenses in this period." in html
    assert "Nothing to break down in this period." in html


def test_profile_filter_keeps_applied_dates_out_of_other_users_view(client):
    """Overview: the filter lives in the query string and nothing is stored."""
    login(client)
    filtered_html(client, date_from=day(5), date_to=day(16))
    client.get("/logout")
    login_new_user(client)

    html = profile_html(client)

    assert f'value="{day(5)}"' not in html
    assert f'value="{day(16)}"' not in html
    assert clear_links(html) == []


# ------------------------------------------------------------------ #
# Add expense (Step 7)                                                #
# ------------------------------------------------------------------ #

def test_profile_links_to_the_add_expense_form(client):
    """Definition of done: the profile shows an "Add expense" link to /expenses/add."""
    login(client)

    html = profile_html(client)

    links = re.findall(r'<a\b[^>]*href="/expenses/add"[^>]*>(.*?)</a>', html, re.S)
    assert any("Add expense" in text for text in links)


# ------------------------------------------------------------------ #
# Edit expense (Step 8)                                               #
# ------------------------------------------------------------------ #

EDIT_HREF = r'href="/expenses/(\d+)/edit"'


def transaction_rows(html):
    """The transaction table's body rows (each one holds a category badge)."""
    return [
        row
        for row in re.findall(r"<tr\b.*?</tr>", html, re.S)
        if '<span class="profile-badge ' in row
    ]


def test_profile_each_transaction_row_links_to_its_own_edit_page(client):
    """Tests to write: each transaction row links to /expenses/<its id>/edit."""
    login(client)
    stored = {row["id"]: row for row in expense_rows()}

    rows = transaction_rows(profile_html(client))

    assert len(rows) == 8
    linked_ids = []
    for row in rows:
        ids = re.findall(EDIT_HREF, row)
        assert len(ids) == 1
        expense_id = int(ids[0])
        linked_ids.append(expense_id)
        # The link's id is the id of the expense shown in that same row.
        assert stored[expense_id]["description"] in row
    assert sorted(linked_ids) == sorted(stored)


def test_profile_edit_links_say_edit_and_name_the_expense(client):
    """Templates: each link reads "Edit" with an aria-label naming the expense."""
    login(client)
    stored = {row["id"]: row for row in expense_rows()}

    html = profile_html(client)

    links = re.findall(r'<a\b[^>]*href="/expenses/\d+/edit"[^>]*>.*?</a>', html, re.S)
    assert len(links) == 8
    for link in links:
        expense_id = int(re.search(EDIT_HREF, link).group(1))
        assert re.search(r">\s*Edit\s*</a>", link)
        assert 'class="profile-edit-link"' in link
        assert f'aria-label="Edit {stored[expense_id]["description"]}"' in link


def test_profile_edit_link_for_expense_without_description_is_labelled_edit_expense(
    client,
):
    """Templates: the aria-label is "Edit expense" when there is no description."""
    user_id = login_new_user(client)
    add_expense(user_id, 450.0, "Health", "2026-01-15", None)

    html = profile_html(client)

    links = re.findall(r'<a\b[^>]*href="/expenses/\d+/edit"[^>]*>', html)
    assert len(links) == 1
    assert 'aria-label="Edit expense"' in links[0]


def test_profile_table_has_an_actions_column_header(client):
    """Templates: the table's last column has the (visually hidden) header "Actions"."""
    login(client)

    html = profile_html(client)

    headers = re.findall(r"<th\b[^>]*>(.*?)</th>", html, re.S)
    assert headers
    assert re.sub(r"<[^>]+>", "", headers[-1]).strip() == "Actions"


def test_profile_for_user_with_no_expenses_has_no_edit_links(client):
    """Tests to write: a user with no expenses sees no edit links."""
    login_new_user(client)

    html = profile_html(client)

    assert "No expenses yet." in html
    assert re.findall(EDIT_HREF, html) == []
    assert "profile-edit-link" not in html


def test_profile_never_links_to_another_users_expenses(client):
    """Rules: a user only gets edit links for their own expenses."""
    user_id = login_new_user(client)
    add_expense(user_id, 75.0, "Food", "2026-01-15", "Evening chai")
    own_ids = [row["id"] for row in expense_rows(user_id)]

    html = profile_html(client)

    assert [int(i) for i in re.findall(EDIT_HREF, html)] == own_ids


def test_profile_filtered_rows_link_to_their_edit_pages(client):
    """Templates: every row of the transaction table holds its edit link."""
    login(client)
    stored = {row["id"]: row for row in expense_rows()}

    rows = transaction_rows(filtered_html(client, date_from=day(5), date_to=day(16)))

    assert len(rows) == 4
    for row in rows:
        ids = re.findall(EDIT_HREF, row)
        assert len(ids) == 1
        assert stored[int(ids[0])]["description"] in row


# ------------------------------------------------------------------ #
# Delete expense (Step 9)                                             #
# ------------------------------------------------------------------ #

DELETE_HREF = r'href="/expenses/(\d+)/delete"'


def test_profile_each_transaction_row_links_to_its_own_delete_page(client):
    """Tests to write: each transaction row links to /expenses/<its id>/delete."""
    login(client)
    stored = {row["id"]: row for row in expense_rows()}

    rows = transaction_rows(profile_html(client))

    assert len(rows) == 8
    linked_ids = []
    for row in rows:
        ids = re.findall(DELETE_HREF, row)
        assert len(ids) == 1
        # The delete link points at the same expense as the row's edit link.
        assert re.findall(EDIT_HREF, row) == ids
        assert stored[int(ids[0])]["description"] in row
        linked_ids.append(int(ids[0]))
    assert sorted(linked_ids) == sorted(stored)


def test_profile_delete_links_say_delete_and_name_the_expense(client):
    """Templates: each link reads "Delete" with an aria-label naming the expense."""
    login(client)
    stored = {row["id"]: row for row in expense_rows()}

    html = profile_html(client)

    links = re.findall(
        r'<a\b[^>]*href="/expenses/\d+/delete"[^>]*>.*?</a>', html, re.S
    )
    assert len(links) == 8
    for link in links:
        expense_id = int(re.search(DELETE_HREF, link).group(1))
        assert re.search(r">\s*Delete\s*</a>", link)
        assert 'class="profile-delete-link"' in link
        assert f'aria-label="Delete {stored[expense_id]["description"]}"' in link


def test_profile_delete_link_for_expense_without_description_is_labelled_delete_expense(
    client,
):
    """Templates: the aria-label is "Delete expense" when there is no description."""
    user_id = login_new_user(client)
    add_expense(user_id, 450.0, "Health", "2026-01-15", None)

    html = profile_html(client)

    links = re.findall(r'<a\b[^>]*href="/expenses/\d+/delete"[^>]*>', html)
    assert len(links) == 1
    assert 'aria-label="Delete expense"' in links[0]


def test_profile_for_user_with_no_expenses_has_no_delete_links(client):
    """Tests to write: a user with no expenses sees no delete links."""
    login_new_user(client)

    html = profile_html(client)

    assert "No expenses yet." in html
    assert re.findall(DELETE_HREF, html) == []
    assert "profile-delete-link" not in html


def test_profile_delete_links_are_plain_links_not_forms(client):
    """Templates: "Delete" is a link to the confirmation page, not a form."""
    login(client)

    html = profile_html(client)

    assert not re.search(r'<form\b[^>]*action="/expenses/\d+/delete"', html)
