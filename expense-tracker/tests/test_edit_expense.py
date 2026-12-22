"""Route tests for GET/POST /expenses/<id>/edit (Step 8: Edit Expense)."""

import re
from datetime import date, timedelta

import pytest

from conftest import (
    assert_redirects_to,
    expense_rows,
    field_tag,
    login,
    login_new_user,
    option_attrs,
    profile_html,
)
from database.db import create_expense

MSG_MISSING = "Please fill in the amount, category and date."
MSG_AMOUNT = "Please enter an amount greater than zero."
MSG_DECIMALS = "Amounts can have at most two decimal places."
MSG_TOO_LARGE = "That amount is too large."
MSG_CATEGORY = "Please choose a category from the list."
MSG_DATE = "Please enter a valid date."
MSG_FUTURE = "The date cannot be in the future."
MSG_DESCRIPTION = "Descriptions can be at most 200 characters."
ALL_ERRORS = (
    MSG_MISSING,
    MSG_AMOUNT,
    MSG_DECIMALS,
    MSG_TOO_LARGE,
    MSG_CATEGORY,
    MSG_DATE,
    MSG_FUTURE,
    MSG_DESCRIPTION,
)
MSG_UPDATED = "Expense updated."

SEVEN_CATEGORIES = [
    "Food",
    "Transport",
    "Bills",
    "Health",
    "Entertainment",
    "Shopping",
    "Other",
]

TODAY = "<today>"
TOMORROW = "<tomorrow>"
MISSING_ID = 99999
# One past the largest integer SQLite can store.
TOO_LARGE_ID = 2**63


# ------------------------------------------------------------------ #
# Helpers                                                             #
# ------------------------------------------------------------------ #

def today():
    return date.today().isoformat()


def tomorrow():
    return (date.today() + timedelta(days=1)).isoformat()


def edit_url(expense_id):
    return f"/expenses/{expense_id}/edit"


def expense_named(description):
    """The one stored expense with this description (ids are never hardcoded)."""
    rows = [row for row in expense_rows() if row["description"] == description]
    assert len(rows) == 1, f"expected one expense named {description!r}"
    return rows[0]


def expense_with_id(expense_id):
    rows = [row for row in expense_rows() if row["id"] == expense_id]
    assert len(rows) == 1
    return rows[0]


def electricity_bill():
    """The seed user's ₹1,850.00 Bills expense that the spec edits."""
    return expense_named("Electricity bill")


def edit_form(**overrides):
    """A valid form whose every value differs from the seeded "Electricity bill"."""
    form = {
        "amount": "250.50",
        "category": "Food",
        "date": today(),
        "description": "Lunch at office",
    }
    form.update(overrides)
    return {
        key: today() if value == TODAY else tomorrow() if value == TOMORROW else value
        for key, value in form.items()
    }


def post_edit(client, expense_id, **overrides):
    return client.post(edit_url(expense_id), data=edit_form(**overrides))


def selected_categories(html):
    return [c for c in SEVEN_CATEGORIES if "selected" in option_attrs(html, c)]


def edit_form_index(html, expense_id):
    """Position of the edit form's opening tag in the page."""
    match = re.search(
        rf'<form\b[^>]*action="{re.escape(edit_url(expense_id))}"[^>]*>', html
    )
    assert match is not None
    return match.start()


def profile_row(html, text):
    """The transaction-table row of the profile page that contains this text."""
    rows = [
        row
        for row in re.findall(r"<tr\b.*?</tr>", html, re.S)
        if "profile-badge" in row and text in row
    ]
    assert len(rows) == 1, f"expected one transaction row containing {text!r}"
    return rows[0]


# ------------------------------------------------------------------ #
# Access rules                                                        #
# ------------------------------------------------------------------ #

def test_edit_get_redirects_to_login_when_signed_out(client):
    """Definition of done: signed out, visiting the edit URL redirects to /login."""
    assert_redirects_to(client.get(edit_url(electricity_bill()["id"])), "/login")


def test_edit_post_redirects_to_login_when_signed_out_and_changes_nothing(client):
    """Tests to write: POST without login redirects to /login and changes nothing."""
    before = expense_rows()

    response = post_edit(client, electricity_bill()["id"])

    assert_redirects_to(response, "/login")
    assert expense_rows() == before


@pytest.mark.parametrize("method", ["get", "post"])
def test_signed_out_visitor_is_redirected_for_an_id_that_does_not_exist(client, method):
    """Rules: the guard runs before the lookup, so every id redirects when signed out."""
    before = expense_rows()

    if method == "get":
        response = client.get(edit_url(MISSING_ID))
    else:
        response = post_edit(client, MISSING_ID)

    assert_redirects_to(response, "/login")
    assert expense_rows() == before


@pytest.mark.parametrize("method", ["get", "post"])
def test_edit_with_deleted_user_clears_session_and_redirects(client, method):
    """Tests to write: a session whose user was deleted is cleared and sent to /login."""
    with client.session_transaction() as session:
        session["user_id"] = 9999
        session["user_name"] = "Ghost"
    expense_id = electricity_bill()["id"]
    before = expense_rows()

    if method == "get":
        response = client.get(edit_url(expense_id))
    else:
        response = post_edit(client, expense_id)

    assert_redirects_to(response, "/login")
    with client.session_transaction() as session:
        assert "user_id" not in session
    assert expense_rows() == before


# ------------------------------------------------------------------ #
# The pre-filled form (GET)                                           #
# ------------------------------------------------------------------ #

def test_edit_form_returns_200_and_shows_the_stored_values(client):
    """Tests to write: GET shows the amount (two decimals), category, date and description."""
    login(client)
    expense = electricity_bill()

    response = client.get(edit_url(expense["id"]))

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'value="1850.00"' in field_tag(html, "amount")
    assert selected_categories(html) == ["Bills"]
    assert f'value="{expense["date"]}"' in field_tag(html, "date")
    assert 'value="Electricity bill"' in field_tag(html, "description")


def test_edit_form_for_expense_without_description_shows_empty_field(
    client, seed_user_id
):
    """Tests to write: an expense with no description shows an empty description field."""
    expense_id = create_expense(seed_user_id, 450.0, "Health", "2026-01-15")
    login(client)

    response = client.get(edit_url(expense_id))

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'value=""' in field_tag(html, "description")
    assert "None" not in field_tag(html, "description")


@pytest.mark.parametrize(
    "stored, shown",
    [(450.0, "450.00"), (99.5, "99.50"), (125000.0, "125000.00"), (1499.99, "1499.99")],
)
def test_edit_form_amount_has_two_decimals_and_no_thousands_separator(
    client, seed_user_id, stored, shown
):
    """Rules: the amount is pre-filled with two decimals and no thousands separator."""
    expense_id = create_expense(seed_user_id, stored, "Shopping", "2026-01-15", "Saree")
    login(client)

    html = client.get(edit_url(expense_id)).get_data(as_text=True)

    assert f'value="{shown}"' in field_tag(html, "amount")


def test_edit_form_has_title_heading_subtitle_and_save_button(client):
    """Templates: title "Edit expense — Spendly", heading, subtitle, "Save changes"."""
    login(client)

    html = client.get(edit_url(electricity_bill()["id"])).get_data(as_text=True)

    assert re.search(r"<title>\s*Edit expense — Spendly\s*</title>", html)
    assert re.search(r"<h1\b[^>]*>\s*Edit expense\s*</h1>", html)
    assert "Change the details and save." in html
    assert re.search(r"<button\b[^>]*>\s*Save changes\s*</button>", html)


def test_edit_form_posts_to_its_own_edit_url(client):
    """Templates: one plain POST form whose action is the expense's edit URL."""
    login(client)
    expense_id = electricity_bill()["id"]

    html = client.get(edit_url(expense_id)).get_data(as_text=True)

    forms = [
        tag
        for tag in re.findall(r"<form\b[^>]*>", html)
        if f'action="{edit_url(expense_id)}"' in tag
    ]
    assert len(forms) == 1
    assert 'method="post"' in forms[0].lower()


def test_edit_form_cancel_link_goes_to_profile_without_saving(client):
    """Definition of done: "Cancel" returns to /profile without saving."""
    login(client)
    before = expense_rows()

    html = client.get(edit_url(electricity_bill()["id"])).get_data(as_text=True)

    links = re.findall(r"<a\b[^>]*>\s*Cancel\s*</a>", html)
    assert len(links) == 1
    assert 'href="/profile"' in links[0]
    assert MSG_UPDATED not in profile_html(client)
    assert expense_rows() == before


def test_edit_form_has_no_id_or_user_id_field(client):
    """Rules: the form has no id or user_id field."""
    login(client)

    html = client.get(edit_url(electricity_bill()["id"])).get_data(as_text=True)

    assert 'name="id"' not in html
    assert 'name="user_id"' not in html


def test_edit_form_date_is_capped_at_today(client):
    """Rules: the date field's max is today, as on the add form."""
    login(client)

    html = client.get(edit_url(electricity_bill()["id"])).get_data(as_text=True)

    assert f'max="{today()}"' in field_tag(html, "date")


def test_edit_form_shows_no_error_before_submitting(client):
    """Templates: the error message is shown only after a failed validation."""
    login(client)

    html = client.get(edit_url(electricity_bill()["id"])).get_data(as_text=True)

    for message in ALL_ERRORS:
        assert message not in html


def test_get_does_not_change_the_expense(client):
    """Routes: GET only shows the form."""
    login(client)
    before = expense_rows()

    client.get(edit_url(electricity_bill()["id"]))

    assert expense_rows() == before


# ------------------------------------------------------------------ #
# An expense whose stored date is in the future                       #
# ------------------------------------------------------------------ #

def test_expense_with_future_date_still_opens_with_its_date_shown(client, seed_user_id):
    """Rules: an expense dated in the future still opens in the form with its date."""
    expense_id = create_expense(
        seed_user_id, 300.0, "Food", tomorrow(), "Advance cake order"
    )
    login(client)

    response = client.get(edit_url(expense_id))

    assert response.status_code == 200
    tag = field_tag(response.get_data(as_text=True), "date")
    assert f'value="{tomorrow()}"' in tag
    assert f'max="{today()}"' in tag


def test_saving_a_future_dated_expense_requires_a_date_not_in_the_future(
    client, seed_user_id
):
    """Rules: saving a future-dated expense requires a date that is not in the future."""
    expense_id = create_expense(
        seed_user_id, 300.0, "Food", tomorrow(), "Advance cake order"
    )
    login(client)
    before = expense_with_id(expense_id)

    rejected = client.post(
        edit_url(expense_id),
        data={
            "amount": "300.00",
            "category": "Food",
            "date": tomorrow(),
            "description": "Advance cake order",
        },
    )

    assert rejected.status_code == 200
    assert MSG_FUTURE in rejected.get_data(as_text=True)
    assert expense_with_id(expense_id) == before

    accepted = client.post(
        edit_url(expense_id),
        data={
            "amount": "300.00",
            "category": "Food",
            "date": today(),
            "description": "Advance cake order",
        },
    )

    assert_redirects_to(accepted, "/profile")
    assert expense_with_id(expense_id)["date"] == today()


# ------------------------------------------------------------------ #
# A valid POST                                                        #
# ------------------------------------------------------------------ #

def test_valid_post_redirects_to_profile(client):
    """Tests to write: a valid POST redirects to /profile (unfiltered)."""
    login(client)

    response = post_edit(client, electricity_bill()["id"])

    assert_redirects_to(response, "/profile")


def test_valid_post_shows_confirmation_and_the_new_values_on_profile(client):
    """Tests to write: the profile then shows "Expense updated." and the new values."""
    login(client)
    expense_id = electricity_bill()["id"]

    post_edit(
        client, expense_id, amount="999.50", category="Shopping",
        description="Diwali lights",
    )
    html = profile_html(client)

    assert MSG_UPDATED in html
    assert "Electricity bill" not in html
    row = profile_row(html, "Diwali lights")
    assert "₹999.50" in row
    assert "profile-badge-shopping" in row
    assert edit_url(expense_id) in row


def test_valid_post_stores_new_values_and_keeps_id_owner_and_created_at(
    client, seed_user_id
):
    """Database changes: id, user_id and created_at are never changed by an edit."""
    login(client)
    before = electricity_bill()

    post_edit(
        client, before["id"], amount="999.50", category="Shopping",
        date="2026-01-15", description="Diwali lights",
    )

    after = expense_with_id(before["id"])
    assert after["amount"] == pytest.approx(999.5)
    assert after["category"] == "Shopping"
    assert after["date"] == "2026-01-15"
    assert after["description"] == "Diwali lights"
    assert after["user_id"] == seed_user_id == before["user_id"]
    assert after["created_at"] == before["created_at"]


def test_valid_post_updates_only_that_one_row(client):
    """Overview: saving updates that one row."""
    login(client)
    expense_id = electricity_bill()["id"]
    others_before = [row for row in expense_rows() if row["id"] != expense_id]

    post_edit(client, expense_id)

    rows = expense_rows()
    assert [row for row in rows if row["id"] != expense_id] == others_before
    assert len(rows) == len(others_before) + 1


def test_changing_electricity_bill_to_2000_changes_total_and_keeps_count(client):
    """Tests to write: ₹1,850.00 to ₹2,000.00 gives total ₹5,299.00 and still 8."""
    login(client)
    before = profile_html(client)
    assert '<p class="profile-stat-value">₹5,149.00</p>' in before
    assert "₹1,850.00" in profile_row(before, "Electricity bill")

    response = post_edit(
        client, electricity_bill()["id"], amount="2000", category="Bills",
        description="Electricity bill",
    )
    html = profile_html(client)

    assert_redirects_to(response, "/profile")
    assert MSG_UPDATED in html
    assert '<p class="profile-stat-value">₹5,299.00</p>' in html
    assert '<p class="profile-stat-value">8</p>' in html
    assert html.count('<span class="profile-badge ') == 8
    assert "₹2,000.00" in profile_row(html, "Electricity bill")


def test_reloading_profile_does_not_repeat_the_message(client):
    """Definition of done: reloading the profile page does not repeat the message."""
    login(client)
    post_edit(client, electricity_bill()["id"], amount="2000")

    first = profile_html(client)
    reloaded = profile_html(client)

    assert MSG_UPDATED in first
    assert MSG_UPDATED not in reloaded


def test_changing_category_moves_the_amount_in_the_breakdown(client):
    """Definition of done: changing Bills to Food moves the amount in the breakdown."""
    login(client)
    before = profile_html(client)
    assert before.count('class="profile-breakdown-row"') == 7
    assert "₹1,850.00 · 36%" in before

    post_edit(
        client, electricity_bill()["id"], amount="1850.00", category="Food",
        description="Electricity bill",
    )
    html = profile_html(client)

    # Bills held only this expense; Food had ₹730.00 and now has ₹2,580.00.
    assert html.count('class="profile-breakdown-row"') == 6
    assert "₹2,580.00 · 50%" in html
    assert "₹1,850.00 · 36%" not in html
    assert "profile-badge-food" in profile_row(html, "Electricity bill")
    assert '<p class="profile-stat-value">₹5,149.00</p>' in html


def test_valid_post_with_empty_description_stores_null_and_profile_shows_dash(client):
    """Tests to write: an empty description stores NULL and the profile shows "—"."""
    user_id = login_new_user(client)
    expense_id = create_expense(user_id, 450.0, "Health", "2026-01-15", "Pharmacy")
    # Count the page's other "—" marks while the expense still has a description.
    dashes_with_description = profile_html(client).count("—")

    response = client.post(
        edit_url(expense_id),
        data={
            "amount": "450.00",
            "category": "Health",
            "date": "2026-01-15",
            "description": "",
        },
    )

    assert_redirects_to(response, "/profile")
    assert expense_with_id(expense_id)["description"] is None
    html = profile_html(client)
    assert "Pharmacy" not in html
    # The only new "—" on the page is the one standing in for the description.
    assert html.count("—") == dashes_with_description + 1


def test_posting_the_form_unchanged_succeeds_and_leaves_the_row_as_it_was(
    client, seed_user_id
):
    """Tests to write: posting the form unchanged succeeds and leaves the row as it was."""
    expense_id = create_expense(seed_user_id, 450.0, "Health", "2026-01-15", "Pharmacy")
    login(client)
    before = expense_rows()

    response = client.post(
        edit_url(expense_id),
        data={
            "amount": "450.00",
            "category": "Health",
            "date": "2026-01-15",
            "description": "Pharmacy",
        },
    )

    assert_redirects_to(response, "/profile")
    assert expense_rows() == before
    assert MSG_UPDATED in profile_html(client)


def test_id_and_user_id_in_post_body_are_ignored(client, seed_user_id, empty_user_id):
    """Tests to write: the expense in the URL is updated and stays with its owner."""
    login(client)
    target = electricity_bill()
    decoy = expense_named("Weekly groceries")

    response = post_edit(
        client, target["id"], id=str(decoy["id"]), user_id=str(empty_user_id)
    )

    assert_redirects_to(response, "/profile")
    after = expense_with_id(target["id"])
    assert after["user_id"] == seed_user_id
    assert after["amount"] == pytest.approx(250.5)
    assert after["description"] == "Lunch at office"
    assert expense_with_id(decoy["id"]) == decoy
    assert expense_rows(empty_user_id) == []
    assert len(expense_rows(seed_user_id)) == 8


def test_description_with_html_is_escaped_in_edit_form_and_on_profile(client):
    """Tests to write: a <script> description is shown escaped in the form and profile."""
    login(client)
    expense_id = electricity_bill()["id"]
    typed = "<script>alert(1)</script>"
    escaped = "&lt;script&gt;alert(1)&lt;/script&gt;"

    response = post_edit(client, expense_id, description=typed)

    assert_redirects_to(response, "/profile")
    assert expense_with_id(expense_id)["description"] == typed
    profile = profile_html(client)
    assert typed not in profile
    assert escaped in profile
    form = client.get(edit_url(expense_id)).get_data(as_text=True)
    assert typed not in form
    assert escaped in field_tag_with_entities(form, "description")


def field_tag_with_entities(html, name):
    """Like field_tag(), for a value that holds escaped angle brackets."""
    match = re.search(rf'<input\b[^<]*name="{name}"[^<]*>', html)
    assert match is not None, f"no form field named {name!r}"
    return match.group(0)


# ------------------------------------------------------------------ #
# Another user's expense, and ids that do not exist                   #
# ------------------------------------------------------------------ #

def test_get_for_another_users_expense_returns_404(client):
    """Tests to write: GET for another user's expense returns 404."""
    expense_id = electricity_bill()["id"]
    login_new_user(client)

    response = client.get(edit_url(expense_id))

    assert response.status_code == 404
    html = response.get_data(as_text=True)
    assert "Electricity bill" not in html
    assert "1850" not in html


def test_post_for_another_users_expense_returns_404_and_changes_nothing(client):
    """Tests to write: POST for another user's expense returns 404 and changes nothing."""
    expense_id = electricity_bill()["id"]
    user_id = login_new_user(client)
    before = expense_rows()

    response = post_edit(client, expense_id)

    assert response.status_code == 404
    assert expense_rows() == before
    assert expense_rows(user_id) == []
    assert MSG_UPDATED not in profile_html(client)


def test_get_for_an_id_that_does_not_exist_returns_404(client):
    """Definition of done: visiting /expenses/99999/edit shows a 404 page."""
    login(client)

    assert client.get(edit_url(MISSING_ID)).status_code == 404


def test_post_for_an_id_that_does_not_exist_returns_404_and_writes_nothing(client):
    """Tests to write: POST for an id that does not exist returns 404."""
    login(client)
    before = expense_rows()

    response = post_edit(client, MISSING_ID)

    assert response.status_code == 404
    assert expense_rows() == before
    assert MSG_UPDATED not in profile_html(client)


@pytest.mark.parametrize("method", ["get", "post"])
def test_another_users_expense_gives_the_same_404_as_a_missing_one(client, method):
    """Rules: a missing expense and another user's give the same response."""
    expense_id = electricity_bill()["id"]
    login_new_user(client)

    if method == "get":
        other = client.get(edit_url(expense_id))
        missing = client.get(edit_url(MISSING_ID))
    else:
        other = post_edit(client, expense_id)
        missing = post_edit(client, MISSING_ID)

    assert other.status_code == missing.status_code == 404
    assert other.get_data(as_text=True) == missing.get_data(as_text=True)


def test_invalid_post_for_another_users_expense_is_still_404(client):
    """Rules: another user's expense is 404 on POST, whatever the form holds."""
    expense_id = electricity_bill()["id"]
    login_new_user(client)
    before = expense_rows()

    response = post_edit(client, expense_id, amount="0")

    assert response.status_code == 404
    assert MSG_AMOUNT not in response.get_data(as_text=True)
    assert expense_rows() == before


def test_owner_still_sees_their_expense_unchanged_after_another_users_attempt(client):
    """Definition of done: after a second user's attempt, that expense is unchanged."""
    expense_id = electricity_bill()["id"]
    login_new_user(client)
    client.get(edit_url(expense_id))
    post_edit(client, expense_id)
    client.get("/logout")
    login(client)

    html = profile_html(client)

    assert "₹1,850.00" in profile_row(html, "Electricity bill")
    assert '<p class="profile-stat-value">₹5,149.00</p>' in html
    assert "Lunch at office" not in html


def test_user_can_edit_their_own_expense_but_it_stays_off_other_profiles(client):
    """Rules: an edit never moves an expense to another user."""
    user_id = login_new_user(client)
    expense_id = create_expense(user_id, 75.0, "Food", "2026-01-15", "Cutting chai")

    response = post_edit(client, expense_id, amount="90", description="Chai and samosa")

    assert_redirects_to(response, "/profile")
    own = profile_html(client)
    assert "Chai and samosa" in own
    assert '<p class="profile-stat-value">₹90.00</p>' in own
    assert [row["id"] for row in expense_rows(user_id)] == [expense_id]

    client.get("/logout")
    login(client)
    demo = profile_html(client)
    assert "Chai and samosa" not in demo
    assert '<p class="profile-stat-value">₹5,149.00</p>' in demo
    assert '<p class="profile-stat-value">8</p>' in demo


# ------------------------------------------------------------------ #
# Validation errors                                                   #
# ------------------------------------------------------------------ #

VALIDATION_CASES = [
    pytest.param({"amount": ""}, MSG_MISSING, id="missing-amount"),
    pytest.param({"category": ""}, MSG_MISSING, id="missing-category"),
    pytest.param({"date": ""}, MSG_MISSING, id="missing-date"),
    pytest.param({"amount": "abc"}, MSG_AMOUNT, id="amount-abc"),
    pytest.param({"amount": "0"}, MSG_AMOUNT, id="amount-0"),
    pytest.param({"amount": "-5"}, MSG_AMOUNT, id="amount-negative"),
    pytest.param({"amount": "nan"}, MSG_AMOUNT, id="amount-nan"),
    pytest.param({"amount": "inf"}, MSG_AMOUNT, id="amount-inf"),
    pytest.param({"amount": "10.999"}, MSG_DECIMALS, id="amount-three-decimals"),
    pytest.param({"amount": "10000001"}, MSG_TOO_LARGE, id="amount-too-large"),
    pytest.param({"category": "Travel"}, MSG_CATEGORY, id="category-not-in-list"),
    pytest.param({"date": "not-a-date"}, MSG_DATE, id="date-not-a-date"),
    pytest.param({"date": TOMORROW}, MSG_FUTURE, id="date-tomorrow"),
    pytest.param({"description": "d" * 201}, MSG_DESCRIPTION, id="description-201"),
]


@pytest.mark.parametrize("overrides, message", VALIDATION_CASES)
def test_validation_error_returns_200_with_its_message(client, overrides, message):
    """Tests to write: each validation error returns 200 and shows its message."""
    login(client)

    response = post_edit(client, electricity_bill()["id"], **overrides)

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert message in html
    for other in ALL_ERRORS:
        if other != message:
            assert other not in html


@pytest.mark.parametrize("overrides, message", VALIDATION_CASES)
def test_validation_error_leaves_the_row_unchanged(client, overrides, message):
    """Tests to write: a validation error leaves the row unchanged."""
    login(client)
    before = expense_rows()

    post_edit(client, electricity_bill()["id"], **overrides)

    assert expense_rows() == before
    html = profile_html(client)
    assert MSG_UPDATED not in html
    assert '<p class="profile-stat-value">₹5,149.00</p>' in html
    assert '<p class="profile-stat-value">8</p>' in html


@pytest.mark.parametrize("overrides, message", VALIDATION_CASES)
def test_validation_error_keeps_the_typed_values_not_the_stored_ones(
    client, overrides, message
):
    """Rules: the form is re-rendered with the typed values (not the stored ones)."""
    login(client)
    expense_id = electricity_bill()["id"]
    form = edit_form(**overrides)

    html = client.post(edit_url(expense_id), data=form).get_data(as_text=True)

    for name in ("amount", "date", "description"):
        assert f'value="{form[name]}"' in field_tag(html, name)
    # The stored category is Bills; only what was typed may be selected.
    expected = [form["category"]] if form["category"] in SEVEN_CATEGORIES else []
    assert selected_categories(html) == expected


def test_validation_error_page_is_still_the_edit_form_with_an_alert(client):
    """Templates: the error is shown above the edit form with role="alert"."""
    login(client)
    expense_id = electricity_bill()["id"]

    html = post_edit(client, expense_id, amount="0").get_data(as_text=True)

    assert re.search(r"<h1\b[^>]*>\s*Edit expense\s*</h1>", html)
    assert re.search(r"<button\b[^>]*>\s*Save changes\s*</button>", html)
    assert html.count(MSG_AMOUNT) == 1
    assert html.index(MSG_AMOUNT) < edit_form_index(html, expense_id)
    alert = re.search(r'<[a-z0-9]+\b[^>]*role="alert"[^>]*>(.*?)</', html, re.S)
    assert alert is not None
    assert MSG_AMOUNT in alert.group(1)
    assert f'max="{today()}"' in field_tag(html, "date")


def test_post_with_no_fields_at_all_asks_for_the_required_ones(client):
    """Tests to write: missing fields show the fill-in message and change nothing."""
    login(client)
    before = expense_rows()

    response = client.post(edit_url(electricity_bill()["id"]), data={})

    assert response.status_code == 200
    assert MSG_MISSING in response.get_data(as_text=True)
    assert expense_rows() == before


@pytest.mark.parametrize(
    "overrides, message",
    [
        pytest.param({"amount": "", "date": TOMORROW}, MSG_MISSING, id="missing-before-future"),
        pytest.param({"amount": "0", "category": "Travel"}, MSG_AMOUNT, id="amount-before-category"),
        pytest.param({"category": "Travel", "date": "not-a-date"}, MSG_CATEGORY, id="category-before-date"),
        pytest.param({"date": TOMORROW, "description": "d" * 201}, MSG_FUTURE, id="future-before-description"),
    ],
)
def test_only_the_first_error_is_shown_in_the_same_order_as_the_add_form(
    client, overrides, message
):
    """Rules: validate_expense() is reused: same rules, same order, same messages."""
    login(client)
    before = expense_rows()

    response = post_edit(client, electricity_bill()["id"], **overrides)

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert message in html
    for other in ALL_ERRORS:
        if other != message:
            assert other not in html
    assert expense_rows() == before


# ------------------------------------------------------------------ #
# An id too large for SQLite                                          #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize("method", ["get", "post"])
def test_id_too_large_for_sqlite_returns_404(client, method):
    """An id SQLite cannot store is a missing expense, not a server error."""
    login(client)
    before = expense_rows()

    response = getattr(client, method)(edit_url(TOO_LARGE_ID), data=edit_form())

    assert response.status_code == 404
    assert expense_rows() == before
