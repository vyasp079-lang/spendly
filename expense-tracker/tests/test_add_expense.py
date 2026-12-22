"""Route tests for GET/POST /expenses/add (Step 7: Add Expense)."""

import re
from datetime import date, timedelta

import pytest

from conftest import expense_rows
from database.db import CATEGORIES, create_user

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


# ------------------------------------------------------------------ #
# Helpers                                                             #
# ------------------------------------------------------------------ #

def today():
    return date.today().isoformat()


def tomorrow():
    return (date.today() + timedelta(days=1)).isoformat()


def login(client, email="demo@spendly.com", password="demo123"):
    """Sign in through the real login form."""
    return client.post("/login", data={"email": email, "password": password})


def login_new_user(client):
    """Create a second user with no expenses and sign in as them."""
    user_id = create_user("Asha Rao", "asha@example.com", "password123")
    login(client, "asha@example.com", "password123")
    return user_id


def valid_form(**overrides):
    """The spec's example expense: ₹250.50 of Food today, "Lunch at office"."""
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


def post_expense(client, **overrides):
    return client.post("/expenses/add", data=valid_form(**overrides))


def profile_html(client):
    response = client.get("/profile")
    assert response.status_code == 200
    return response.get_data(as_text=True)


def expense_count():
    return len(expense_rows())


def field_tag(html, name):
    """The opening tag of the form control with this name."""
    match = re.search(rf'<(?:input|select)\b[^>]*name="{name}"[^>]*>', html)
    assert match is not None, f"no form field named {name!r}"
    return match.group(0)


def option_attrs(html, category):
    """Attributes of the <option> whose visible text is this category."""
    match = re.search(
        rf"<option\b([^>]*)>\s*{re.escape(category)}\s*</option>", html
    )
    assert match is not None, f"no <option> for {category!r}"
    return match.group(1)


def add_form_index(html):
    """Position of the add-expense form's opening tag in the page."""
    match = re.search(r'<form\b[^>]*action="/expenses/add"[^>]*>', html)
    assert match is not None
    return match.start()


def assert_redirects_to(response, path):
    assert response.status_code == 302
    assert response.headers["Location"].endswith(path)


# ------------------------------------------------------------------ #
# Access rules                                                        #
# ------------------------------------------------------------------ #

def test_add_expense_get_redirects_to_login_when_signed_out(client):
    """Definition of done: signed out, visiting /expenses/add redirects to /login."""
    assert_redirects_to(client.get("/expenses/add"), "/login")


def test_add_expense_post_redirects_to_login_when_signed_out_and_adds_no_row(client):
    """Tests to write: POST without login redirects to /login and adds no row."""
    before = expense_count()

    response = post_expense(client)

    assert_redirects_to(response, "/login")
    assert expense_count() == before


@pytest.mark.parametrize("method", ["get", "post"])
def test_add_expense_with_deleted_user_clears_session_and_redirects(client, method):
    """Rules: a session whose user no longer exists is cleared and sent to /login."""
    with client.session_transaction() as session:
        session["user_id"] = 9999
        session["user_name"] = "Ghost"
    before = expense_count()

    if method == "get":
        response = client.get("/expenses/add")
    else:
        response = post_expense(client)

    assert_redirects_to(response, "/login")
    with client.session_transaction() as session:
        assert "user_id" not in session
    assert expense_count() == before


# ------------------------------------------------------------------ #
# The form (GET)                                                      #
# ------------------------------------------------------------------ #

def test_add_expense_form_returns_200_and_shows_the_four_fields(client):
    """Tests to write: GET while logged in returns 200 and shows the four fields."""
    login(client)

    response = client.get("/expenses/add")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'type="number"' in field_tag(html, "amount")
    assert field_tag(html, "category").startswith("<select")
    assert 'type="date"' in field_tag(html, "date")
    assert 'type="text"' in field_tag(html, "description")


def test_add_expense_form_marks_amount_category_and_date_required(client):
    """Templates: amount, category and date are required; description is optional."""
    login(client)

    html = client.get("/expenses/add").get_data(as_text=True)

    for name in ("amount", "category", "date"):
        assert "required" in field_tag(html, name)
    assert "required" not in field_tag(html, "description")
    assert 'maxlength="200"' in field_tag(html, "description")


def test_add_expense_form_amount_input_takes_two_decimals_above_zero(client):
    """Templates: the amount input has step 0.01 and min 0.01."""
    login(client)

    tag = field_tag(client.get("/expenses/add").get_data(as_text=True), "amount")

    assert 'step="0.01"' in tag
    assert 'min="0.01"' in tag


@pytest.mark.parametrize(
    "label",
    ["Amount (₹)", "Category", "Date", "Description (optional)"],
)
def test_add_expense_form_has_a_visible_label_for_each_field(client, label):
    """Definition of done: the form shows Amount (₹), Category, Date, Description (optional)."""
    login(client)

    html = client.get("/expenses/add").get_data(as_text=True)

    assert re.search(rf"<label\b[^>]*>\s*{re.escape(label)}\s*</label>", html)


def test_add_expense_form_lists_the_seven_categories_in_order(client):
    """Definition of done: the seven categories are in the list."""
    login(client)

    html = client.get("/expenses/add").get_data(as_text=True)

    assert CATEGORIES == SEVEN_CATEGORIES
    select = re.search(
        r'<select\b[^>]*name="category"[^>]*>(.*?)</select>', html, re.S
    )
    assert select is not None
    options = [
        text.strip()
        for text in re.findall(r"<option\b[^>]*>(.*?)</option>", select.group(1), re.S)
    ]
    assert options == ["Choose a category"] + SEVEN_CATEGORIES


def test_add_expense_form_has_no_category_chosen_at_first(client):
    """Templates: the list starts with an empty "Choose a category" option."""
    login(client)

    html = client.get("/expenses/add").get_data(as_text=True)

    assert 'value=""' in option_attrs(html, "Choose a category")
    for category in SEVEN_CATEGORIES:
        assert "selected" not in option_attrs(html, category)


def test_add_expense_form_prefills_todays_date_and_caps_it_at_today(client):
    """Definition of done: today's date is pre-filled (and max is today)."""
    login(client)

    tag = field_tag(client.get("/expenses/add").get_data(as_text=True), "date")

    assert f'value="{today()}"' in tag
    assert f'max="{today()}"' in tag


def test_add_expense_form_posts_to_expenses_add(client):
    """Templates: a single plain POST form that submits to /expenses/add."""
    login(client)

    html = client.get("/expenses/add").get_data(as_text=True)

    forms = [
        tag
        for tag in re.findall(r"<form\b[^>]*>", html)
        if 'action="/expenses/add"' in tag
    ]
    assert len(forms) == 1
    assert 'method="post"' in forms[0].lower()


def test_add_expense_form_has_heading_title_and_submit_button(client):
    """Templates: title "Add expense — Spendly", heading and "Add expense" button."""
    login(client)

    html = client.get("/expenses/add").get_data(as_text=True)

    assert re.search(r"<title>\s*Add expense — Spendly\s*</title>", html)
    assert re.search(r"<h1\b[^>]*>\s*Add expense\s*</h1>", html)
    assert re.search(r"<button\b[^>]*>\s*Add expense\s*</button>", html)


def test_add_expense_form_cancel_link_goes_to_profile(client):
    """Definition of done: "Cancel" returns to /profile without saving."""
    login(client)
    before = expense_count()

    html = client.get("/expenses/add").get_data(as_text=True)

    links = re.findall(r"<a\b[^>]*>\s*Cancel\s*</a>", html)
    assert len(links) == 1
    assert 'href="/profile"' in links[0]
    assert client.get("/profile").status_code == 200
    assert expense_count() == before


def test_add_expense_form_has_no_user_id_field(client):
    """Rules: the form has no user_id field."""
    login(client)

    html = client.get("/expenses/add").get_data(as_text=True)

    assert 'name="user_id"' not in html


def test_add_expense_form_shows_no_error_before_submitting(client):
    """Templates: the error is shown only when validation fails."""
    login(client)

    html = client.get("/expenses/add").get_data(as_text=True)

    for message in ALL_ERRORS:
        assert message not in html


def test_add_expense_form_shows_rupees_and_no_other_currency(client):
    """Rules: the form shows ₹ and no other currency."""
    login(client)

    html = client.get("/expenses/add").get_data(as_text=True)

    assert "₹" in html
    for symbol in ("$", "€", "£"):
        assert symbol not in html


# ------------------------------------------------------------------ #
# A valid POST                                                        #
# ------------------------------------------------------------------ #

def test_valid_post_redirects_to_profile(client):
    """Definition of done: submitting a valid expense returns to /profile."""
    login(client)

    assert_redirects_to(post_expense(client), "/profile")


def test_valid_post_shows_confirmation_and_the_new_expense_on_profile(client):
    """Tests to write: the profile page then shows "Expense added." and the expense."""
    login(client)

    post_expense(client)
    html = profile_html(client)

    assert "Expense added." in html
    assert "Lunch at office" in html
    assert "₹250.50" in html


def test_valid_post_stores_one_row_with_the_submitted_values(client, seed_user_id):
    """Overview: a valid POST inserts one row into expenses for the signed-in user."""
    login(client)
    before = expense_count()

    post_expense(client)

    rows = expense_rows()
    assert len(rows) == before + 1
    row = rows[-1]
    assert row["user_id"] == seed_user_id
    assert row["amount"] == pytest.approx(250.5)
    assert row["category"] == "Food"
    assert row["date"] == today()
    assert row["description"] == "Lunch at office"


def test_adding_250_50_changes_seed_total_and_transaction_count(client):
    """Definition of done: the profile then shows total ₹5,399.50 and 9 transactions."""
    login(client)

    post_expense(client)
    html = profile_html(client)

    assert '<p class="profile-stat-value">₹5,399.50</p>' in html
    assert '<p class="profile-stat-value">9</p>' in html
    assert html.count('<span class="profile-badge ') == 9


def test_reloading_profile_does_not_add_again_and_message_is_gone(client):
    """Definition of done: a reload does not add the expense again; message is gone."""
    login(client)
    post_expense(client)
    after_post = expense_count()

    first = profile_html(client)
    reloaded = profile_html(client)

    assert "Expense added." in first
    assert "Expense added." not in reloaded
    assert expense_count() == after_post
    assert '<p class="profile-stat-value">9</p>' in reloaded
    assert reloaded.count("Lunch at office") == first.count("Lunch at office")


def test_new_expense_has_its_category_badge(client):
    """Definition of done: "Lunch at office" is listed with a Food badge."""
    login_new_user(client)

    post_expense(client)
    html = profile_html(client)

    assert html.count('<span class="profile-badge ') == 1
    badge = re.search(r'<span class="profile-badge [^>]*>\s*(.*?)\s*</span>', html, re.S)
    assert "profile-badge-food" in badge.group(0)
    assert badge.group(1) == "Food"


def test_newest_expense_is_at_the_top_of_the_history(client):
    """Definition of done: the new expense is at the top of the transaction history."""
    login_new_user(client)
    post_expense(
        client, amount="320", category="Transport", date="2026-01-10",
        description="Monthly bus pass",
    )

    post_expense(client)
    html = profile_html(client)

    assert html.index("Lunch at office") < html.index("Monthly bus pass")


def test_valid_post_with_no_description_saves_null_and_profile_shows_dash(client):
    """Definition of done: no description shows "—" in the description column."""
    user_id = login_new_user(client)
    # A first expense with a description, so the page's other "—" marks (the
    # empty top-category tile, for example) are settled before counting.
    post_expense(client)
    dashes_with_description = profile_html(client).count("—")

    response = post_expense(client, description="")

    assert_redirects_to(response, "/profile")
    rows = expense_rows(user_id)
    assert len(rows) == 2
    assert rows[-1]["description"] is None
    html = profile_html(client)
    assert html.count('<span class="profile-badge ') == 2
    # The only new "—" on the page is the one standing in for the description.
    assert html.count("—") == dashes_with_description + 1


def test_valid_post_without_a_description_field_saves_null(client):
    """Rules: the description is optional and an empty one is stored as NULL."""
    user_id = login_new_user(client)
    form = valid_form()
    del form["description"]

    response = client.post("/expenses/add", data=form)

    assert_redirects_to(response, "/profile")
    rows = expense_rows(user_id)
    assert len(rows) == 1
    assert rows[0]["description"] is None


def test_whitespace_only_description_is_stored_as_null(client):
    """Rules: strip whitespace; an empty description is stored as NULL."""
    user_id = login_new_user(client)

    response = post_expense(client, description="    ")

    assert_redirects_to(response, "/profile")
    assert expense_rows(user_id)[0]["description"] is None


def test_whitespace_is_stripped_from_every_field(client):
    """Rules: strip whitespace from every field."""
    user_id = login_new_user(client)

    response = client.post(
        "/expenses/add",
        data={
            "amount": "  180.00 ",
            "category": " Transport  ",
            "date": f"  {today()} ",
            "description": "   Auto to station  ",
        },
    )

    assert_redirects_to(response, "/profile")
    rows = expense_rows(user_id)
    assert len(rows) == 1
    assert rows[0]["amount"] == pytest.approx(180.0)
    assert rows[0]["category"] == "Transport"
    assert rows[0]["date"] == today()
    assert rows[0]["description"] == "Auto to station"


def test_amount_is_stored_as_a_float(client):
    """Rules: the amount is parsed exactly, then stored as a float."""
    user_id = login_new_user(client)

    post_expense(client, amount="1499.99", category="Shopping", description="New kurta")

    amount = expense_rows(user_id)[0]["amount"]
    assert isinstance(amount, float)
    assert amount == pytest.approx(1499.99)
    assert '<p class="profile-stat-value">₹1,499.99</p>' in profile_html(client)


@pytest.mark.parametrize("category", SEVEN_CATEGORIES)
def test_every_listed_category_is_accepted(client, category):
    """Rules: a category in CATEGORIES is valid."""
    user_id = login_new_user(client)

    response = post_expense(client, category=category)

    assert_redirects_to(response, "/profile")
    assert expense_rows(user_id)[0]["category"] == category


@pytest.mark.parametrize(
    "overrides",
    [
        {"amount": "10000000"},
        {"amount": "0.01"},
        {"amount": "10.99"},
        {"amount": "75"},
        {"date": "2026-01-15"},
        {"date": TODAY},
        {"description": "d" * 200},
    ],
    ids=[
        "amount-exactly-ten-million",
        "smallest-amount",
        "two-decimals",
        "whole-rupees",
        "past-date",
        "today",
        "200-character-description",
    ],
)
def test_values_on_the_allowed_side_of_each_limit_are_saved(client, overrides):
    """Rules: only values beyond the stated limits are rejected."""
    user_id = login_new_user(client)

    response = post_expense(client, **overrides)

    assert_redirects_to(response, "/profile")
    assert len(expense_rows(user_id)) == 1


def test_expense_is_saved_for_logged_in_user_despite_user_id_in_body(
    client, seed_user_id, empty_user_id
):
    """Rules: a user_id sent in the POST body is ignored."""
    login(client)

    response = post_expense(client, user_id=str(empty_user_id))

    assert_redirects_to(response, "/profile")
    assert expense_rows(empty_user_id) == []
    seed_rows = expense_rows(seed_user_id)
    assert len(seed_rows) == 9
    assert seed_rows[-1]["description"] == "Lunch at office"


def test_description_with_html_is_shown_escaped_on_profile(client):
    """Tests to write: a description containing <script> is shown escaped."""
    login_new_user(client)
    typed = "<script>alert(1)</script>"

    post_expense(client, description=typed)
    html = profile_html(client)

    assert typed not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html


# ------------------------------------------------------------------ #
# Validation errors                                                   #
# ------------------------------------------------------------------ #

VALIDATION_CASES = [
    pytest.param({"amount": ""}, MSG_MISSING, id="missing-amount"),
    pytest.param({"category": ""}, MSG_MISSING, id="missing-category"),
    pytest.param({"date": ""}, MSG_MISSING, id="missing-date"),
    pytest.param(
        {"amount": "", "category": "", "date": "", "description": ""},
        MSG_MISSING,
        id="everything-empty",
    ),
    pytest.param({"amount": "   "}, MSG_MISSING, id="whitespace-only-amount"),
    pytest.param({"amount": "abc"}, MSG_AMOUNT, id="amount-abc"),
    pytest.param({"amount": "0"}, MSG_AMOUNT, id="amount-0"),
    pytest.param({"amount": "-5"}, MSG_AMOUNT, id="amount-negative"),
    pytest.param({"amount": "nan"}, MSG_AMOUNT, id="amount-nan"),
    pytest.param({"amount": "inf"}, MSG_AMOUNT, id="amount-inf"),
    pytest.param({"amount": "10.999"}, MSG_DECIMALS, id="amount-three-decimals"),
    pytest.param({"amount": "10000001"}, MSG_TOO_LARGE, id="amount-too-large"),
    pytest.param({"category": "Travel"}, MSG_CATEGORY, id="category-not-in-list"),
    pytest.param({"category": "food"}, MSG_CATEGORY, id="category-wrong-case"),
    pytest.param({"date": "not-a-date"}, MSG_DATE, id="date-not-a-date"),
    pytest.param({"date": "2026-02-30"}, MSG_DATE, id="date-not-on-calendar"),
    pytest.param({"date": TOMORROW}, MSG_FUTURE, id="date-tomorrow"),
    pytest.param({"description": "d" * 201}, MSG_DESCRIPTION, id="description-201"),
]


@pytest.mark.parametrize("overrides, message", VALIDATION_CASES)
def test_validation_error_returns_200_with_its_message(client, overrides, message):
    """Rules: a validation error re-renders the form with HTTP 200 and the message."""
    login(client)

    response = post_expense(client, **overrides)

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert message in html
    for other in ALL_ERRORS:
        if other != message:
            assert other not in html


@pytest.mark.parametrize("overrides, message", VALIDATION_CASES)
def test_validation_error_adds_no_row(client, overrides, message):
    """Rules: on a validation error nothing is written to the database."""
    login(client)
    before = expense_count()

    post_expense(client, **overrides)

    assert expense_count() == before
    html = profile_html(client)
    assert '<p class="profile-stat-value">₹5,149.00</p>' in html
    assert '<p class="profile-stat-value">8</p>' in html


@pytest.mark.parametrize("overrides, message", VALIDATION_CASES)
def test_validation_error_keeps_the_typed_values(client, overrides, message):
    """Definition of done: after a validation error the form still holds the values."""
    login(client)
    form = valid_form(**overrides)

    html = client.post("/expenses/add", data=form).get_data(as_text=True)

    for name in ("amount", "date", "description"):
        typed = form[name].strip()
        if typed:
            assert f'value="{typed}"' in field_tag(html, name)
    if form["category"] in SEVEN_CATEGORIES:
        assert "selected" in option_attrs(html, form["category"])
        for category in SEVEN_CATEGORIES:
            if category != form["category"]:
                assert "selected" not in option_attrs(html, category)


def test_post_with_no_fields_at_all_asks_for_the_required_ones(client):
    """Rules: amount, category or date missing gives the fill-in message."""
    login(client)
    before = expense_count()

    response = client.post("/expenses/add", data={})

    assert response.status_code == 200
    assert MSG_MISSING in response.get_data(as_text=True)
    assert expense_count() == before


def test_validation_error_is_shown_above_the_form_as_an_alert(client):
    """Templates: the error is shown above the form with role="alert"."""
    login(client)

    html = post_expense(client, amount="0").get_data(as_text=True)

    assert html.count(MSG_AMOUNT) == 1
    assert html.index(MSG_AMOUNT) < add_form_index(html)
    alert = re.search(r'<[a-z0-9]+\b[^>]*role="alert"[^>]*>(.*?)</', html, re.S)
    assert alert is not None
    assert MSG_AMOUNT in alert.group(1)


def test_validation_error_page_is_still_the_add_expense_form(client):
    """Rules: on a validation error the form is re-rendered."""
    login(client)

    html = post_expense(client, date=TOMORROW).get_data(as_text=True)

    add_form_index(html)
    for name in ("amount", "category", "date", "description"):
        field_tag(html, name)
    assert f'max="{today()}"' in field_tag(html, "date")


def test_validation_error_does_not_flash_expense_added(client):
    """Rules: "Expense added." is flashed on success only."""
    login(client)

    response = post_expense(client, amount="-5")

    assert "Expense added." not in response.get_data(as_text=True)
    assert "Expense added." not in profile_html(client)


@pytest.mark.parametrize(
    "overrides, message",
    [
        pytest.param({"amount": "", "date": TOMORROW}, MSG_MISSING, id="missing-before-future"),
        pytest.param({"amount": "abc", "category": ""}, MSG_MISSING, id="missing-before-amount"),
        pytest.param({"amount": "0", "category": "Travel"}, MSG_AMOUNT, id="amount-before-category"),
        pytest.param({"amount": "10.999", "date": "not-a-date"}, MSG_DECIMALS, id="decimals-before-date"),
        pytest.param({"amount": "10000001", "category": "Travel"}, MSG_TOO_LARGE, id="too-large-before-category"),
        pytest.param({"category": "Travel", "date": "not-a-date"}, MSG_CATEGORY, id="category-before-date"),
        pytest.param({"date": "not-a-date", "description": "d" * 201}, MSG_DATE, id="date-before-description"),
        pytest.param({"date": TOMORROW, "description": "d" * 201}, MSG_FUTURE, id="future-before-description"),
    ],
)
def test_only_the_first_error_in_the_stated_order_is_shown(client, overrides, message):
    """Rules: validate_expense() returns the first error, checked in the stated order."""
    login(client)
    before = expense_count()

    response = post_expense(client, **overrides)

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert message in html
    for other in ALL_ERRORS:
        if other != message:
            assert other not in html
    assert expense_count() == before


def test_typed_description_with_html_is_escaped_when_form_is_redisplayed(client):
    """Templates: every field keeps what the user typed (shown safely)."""
    login(client)
    typed = '"><script>alert(1)</script>'

    html = post_expense(client, amount="0", description=typed).get_data(as_text=True)

    assert MSG_AMOUNT in html
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html


# ------------------------------------------------------------------ #
# One user's expenses stay with that user                             #
# ------------------------------------------------------------------ #

def test_new_users_first_expense_appears_on_their_own_profile_only(client):
    """Definition of done: a new user's first expense appears on their profile only."""
    user_id = login_new_user(client)

    post_expense(client, amount="75", description="Cutting chai and vada pav")
    own = profile_html(client)

    assert "Cutting chai and vada pav" in own
    assert '<p class="profile-stat-value">₹75.00</p>' in own
    assert '<p class="profile-stat-value">1</p>' in own
    assert "No expenses yet." not in own
    assert len(expense_rows(user_id)) == 1

    client.get("/logout")
    login(client)
    demo = profile_html(client)
    assert "Cutting chai and vada pav" not in demo
    assert '<p class="profile-stat-value">₹5,149.00</p>' in demo
    assert '<p class="profile-stat-value">8</p>' in demo


def test_expense_added_by_demo_user_never_appears_for_another_user(client):
    """Definition of done: one user's expense never appears on another's profile."""
    login(client)
    post_expense(client)
    client.get("/logout")
    login_new_user(client)

    html = profile_html(client)

    assert "Lunch at office" not in html
    assert "Expense added." not in html
    assert '<p class="profile-stat-value">₹0.00</p>' in html
    assert "No expenses yet." in html


# ------------------------------------------------------------------ #
# Profile page: empty-state link                                      #
# ------------------------------------------------------------------ #

ADD_LINK = 'href="/expenses/add"'


def test_new_user_sees_a_link_to_the_form_in_the_empty_state(client):
    """Definition of done: a new user sees a link to the form in "No expenses yet."."""
    login(client)
    with_expenses = profile_html(client).count(ADD_LINK)
    client.get("/logout")
    login_new_user(client)

    html = profile_html(client)

    assert "No expenses yet." in html
    # One more link than a page that has expenses: the one in the empty state.
    assert html.count(ADD_LINK) == with_expenses + 1
    assert html.index("No expenses yet.") < html.rindex(ADD_LINK)


def test_in_this_period_empty_state_has_no_extra_link_to_the_form(client):
    """Templates: the link goes in "No expenses yet.", not the "in this period" state."""
    login(client)
    with_expenses = profile_html(client).count(ADD_LINK)

    response = client.get(
        "/profile", query_string={"date_from": "2000-01-01", "date_to": "2000-12-31"}
    )
    html = response.get_data(as_text=True)

    assert "No expenses in this period." in html
    assert html.count(ADD_LINK) == with_expenses


# ------------------------------------------------------------------ #
# Steps 8 and 9 are still placeholders                                #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize(
    "url, step",
    [("/expenses/1/edit", "Step 8"), ("/expenses/1/delete", "Step 9")],
)
def test_edit_and_delete_still_return_their_placeholder_text(client, url, step):
    """Definition of done: edit and delete still return their placeholder text."""
    login(client)

    response = client.get(url)

    assert response.status_code == 200
    assert f"coming in {step}" in response.get_data(as_text=True)


# ------------------------------------------------------------------ #
# validate_expense() called directly                                  #
# ------------------------------------------------------------------ #

def test_validate_expense_returns_cleaned_dict_and_no_error_for_valid_input():
    """Rules: validate_expense() returns (cleaned, error): a dict and None when valid."""
    from app import validate_expense

    cleaned, error = validate_expense("250.50", "Food", "2026-01-15", "Lunch at office")

    assert error is None
    assert isinstance(cleaned, dict)


@pytest.mark.parametrize(
    "args, message",
    [
        pytest.param(("", "Food", "2026-01-15", ""), MSG_MISSING, id="missing-amount"),
        pytest.param(("0", "Food", "2026-01-15", ""), MSG_AMOUNT, id="amount-0"),
        pytest.param(("10.999", "Food", "2026-01-15", ""), MSG_DECIMALS, id="three-decimals"),
        pytest.param(("10000001", "Food", "2026-01-15", ""), MSG_TOO_LARGE, id="too-large"),
        pytest.param(("120", "Travel", "2026-01-15", ""), MSG_CATEGORY, id="category-not-in-list"),
        pytest.param(("120", "Bills", "not-a-date", ""), MSG_DATE, id="not-a-date"),
        pytest.param(("120", "Bills", "2026-01-15", "d" * 201), MSG_DESCRIPTION, id="description-201"),
    ],
)
def test_validate_expense_returns_none_and_the_message_for_invalid_input(args, message):
    """Rules: validate_expense() returns None and the first error message when invalid."""
    from app import validate_expense

    cleaned, error = validate_expense(*args)

    assert cleaned is None
    assert error == message


# ------------------------------------------------------------------ #
# Limits and stored format not covered above                          #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize(
    "amount, message",
    [
        pytest.param("10000000.01", MSG_TOO_LARGE, id="one-paisa-above-ten-million"),
        pytest.param("-inf", MSG_AMOUNT, id="negative-infinity"),
        pytest.param("-0.01", MSG_AMOUNT, id="negative-paise"),
    ],
)
def test_amounts_just_outside_the_limits_are_rejected(client, amount, message):
    """Rules: not finite, zero or negative, or above 10,000,000 is rejected."""
    login(client)
    before = expense_count()

    response = post_expense(client, amount=amount)

    assert response.status_code == 200
    assert message in response.get_data(as_text=True)
    assert expense_count() == before


def test_date_is_stored_as_yyyy_mm_dd_reformatted_from_the_parsed_date(client):
    """Rules: the date is stored as YYYY-MM-DD text, re-formatted from the parsed date."""
    # The compact ISO form is one date.fromisoformat() accepts (Python 3.11+),
    # so it is a valid date by the spec's rule and must be saved re-formatted.
    assert date.fromisoformat("20260115") == date(2026, 1, 15)
    user_id = login_new_user(client)

    response = post_expense(client, date="20260115")

    assert_redirects_to(response, "/profile")
    rows = expense_rows(user_id)
    assert len(rows) == 1
    assert rows[0]["date"] == "2026-01-15"


# ------------------------------------------------------------------ #
# Template rules                                                      #
# ------------------------------------------------------------------ #

def test_add_expense_page_extends_base_with_the_signed_in_navbar(client):
    """Rules: all templates extend base.html (navbar with the user's name and Sign out)."""
    login_new_user(client)

    html = client.get("/expenses/add").get_data(as_text=True)

    assert "Asha Rao" in html
    assert "Sign out" in html
    assert "main.js" in html


def test_add_expense_page_has_no_inline_styles_and_no_new_javascript(client):
    """Rules: no inline styles and no new JavaScript; the form is a plain POST form."""
    # /login is a page from an earlier step: its scripts are the ones base.html
    # already supplied, so the add-expense page must load exactly the same.
    scripts_before_step_7 = re.findall(
        r"<script\b.*?</script>", client.get("/login").get_data(as_text=True), re.S
    )
    login(client)

    html = client.get("/expenses/add").get_data(as_text=True)

    assert "style=" not in html
    assert "<style" not in html
    assert re.findall(r"<script\b.*?</script>", html, re.S) == scripts_before_step_7
    assert not re.search(r"<[^>]*\son[a-z]+=", html)
