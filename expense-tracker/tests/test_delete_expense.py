"""Route tests for GET/POST /expenses/<id>/delete (Step 9: Delete Expense)."""

import re

import pytest

from conftest import (
    assert_redirects_to,
    expense_rows,
    login,
    login_new_user,
    profile_html,
)
from database.db import create_expense, get_db

MSG_DELETED = "Expense deleted."
MISSING_ID = 99999
# One past the largest integer SQLite can store.
TOO_LARGE_ID = 2**63


# ------------------------------------------------------------------ #
# Helpers                                                             #
# ------------------------------------------------------------------ #

def delete_url(expense_id):
    return f"/expenses/{expense_id}/delete"


def expense_named(description):
    """The one stored expense with this description (ids are never hardcoded)."""
    rows = [row for row in expense_rows() if row["description"] == description]
    assert len(rows) == 1, f"expected one expense named {description!r}"
    return rows[0]


def electricity_bill():
    """The seed user's ₹1,850.00 Bills expense that the spec deletes."""
    return expense_named("Electricity bill")


def request_delete(client, method, expense_id):
    if method == "get":
        return client.get(delete_url(expense_id))
    return client.post(delete_url(expense_id))


def summary(html):
    """The confirmation page's description list as {label: value}."""
    pairs = re.findall(r"<dt>(.*?)</dt>\s*<dd>(.*?)</dd>", html, re.S)
    return {label.strip(): value.strip() for label, value in pairs}


def stat_values(html):
    return [
        value.strip()
        for value in re.findall(r'<p class="profile-stat-value">(.*?)</p>', html, re.S)
    ]


def user_count():
    conn = get_db()
    try:
        return conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    finally:
        conn.close()


# ------------------------------------------------------------------ #
# Access rules                                                        #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize("method", ["get", "post"])
def test_delete_redirects_to_login_when_signed_out_and_deletes_nothing(client, method):
    """Tests to write: GET and POST without login redirect to /login; nothing is deleted."""
    before = expense_rows()

    response = request_delete(client, method, electricity_bill()["id"])

    assert_redirects_to(response, "/login")
    assert expense_rows() == before


@pytest.mark.parametrize("method", ["get", "post"])
def test_signed_out_visitor_is_redirected_for_an_id_that_does_not_exist(client, method):
    """Rules: the guard runs before the lookup, so every id redirects when signed out."""
    assert_redirects_to(request_delete(client, method, MISSING_ID), "/login")


@pytest.mark.parametrize("method", ["get", "post"])
def test_delete_with_deleted_user_clears_session_and_redirects(client, method):
    """Tests to write: a session whose user was deleted is cleared and sent to /login."""
    with client.session_transaction() as session:
        session["user_id"] = 9999
        session["user_name"] = "Ghost"
    before = expense_rows()

    response = request_delete(client, method, electricity_bill()["id"])

    assert_redirects_to(response, "/login")
    with client.session_transaction() as session:
        assert "user_id" not in session
    assert expense_rows() == before


# ------------------------------------------------------------------ #
# The confirmation page (GET)                                         #
# ------------------------------------------------------------------ #

def test_confirmation_page_shows_the_expense_and_deletes_nothing(client, seed_user_id):
    """Tests to write: GET returns 200, shows the formatted expense and deletes nothing."""
    expense_id = create_expense(
        seed_user_id, 1250.5, "Bills", "2026-01-05", "Broadband bill"
    )
    login(client)
    before = expense_rows()

    response = client.get(delete_url(expense_id))

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Delete expense" in html
    assert "This cannot be undone." in html
    assert summary(html) == {
        "Date": "5 Jan 2026",
        "Description": "Broadband bill",
        "Category": "Bills",
        "Amount": "₹1,250.50",
    }
    assert expense_rows() == before


def test_confirmation_page_for_the_seeded_electricity_bill(client):
    """Definition of done: the page shows "Electricity bill", Bills and ₹1,850.00."""
    login(client)

    html = client.get(delete_url(electricity_bill()["id"])).get_data(as_text=True)

    shown = summary(html)
    assert shown["Description"] == "Electricity bill"
    assert shown["Category"] == "Bills"
    assert shown["Amount"] == "₹1,850.00"


def test_confirmation_page_for_expense_without_description_shows_a_dash(
    client, seed_user_id
):
    """Tests to write: an expense with no description shows "—"."""
    expense_id = create_expense(seed_user_id, 450.0, "Health", "2026-01-15")
    login(client)

    html = client.get(delete_url(expense_id)).get_data(as_text=True)

    assert summary(html)["Description"] == "—"


def test_confirmation_form_posts_to_the_delete_url_and_cancel_goes_to_profile(client):
    """Tests to write: the form posts to /expenses/<id>/delete; "Cancel" goes to /profile."""
    login(client)
    expense_id = electricity_bill()["id"]

    html = client.get(delete_url(expense_id)).get_data(as_text=True)

    form = re.search(r"<form\b[^>]*>.*?</form>", html, re.S)
    assert form is not None
    opening_tag = re.match(r"<form\b[^>]*>", form.group(0)).group(0)
    assert 'method="post"' in opening_tag
    assert f'action="{delete_url(expense_id)}"' in opening_tag
    # The form carries no fields: the id is in the URL, the owner in the session.
    assert not re.search(r"<(?:input|select|textarea)\b", form.group(0))
    assert re.search(r"<button\b[^>]*type=\"submit\"[^>]*>\s*Delete expense\s*</button>", form.group(0))
    assert re.search(r'<a\b[^>]*href="/profile"[^>]*>\s*Cancel\s*</a>', form.group(0))


def test_reloading_the_confirmation_page_never_deletes(client):
    """Rules: a GET never deletes, however many times it is requested."""
    login(client)
    expense_id = electricity_bill()["id"]
    before = expense_rows()

    for _ in range(3):
        assert client.get(delete_url(expense_id)).status_code == 200

    assert expense_rows() == before


def test_head_request_never_deletes(client):
    """Rules: only a POST deletes. Flask routes HEAD to any view that accepts GET."""
    login(client)
    before = expense_rows()

    response = client.head(delete_url(electricity_bill()["id"]))

    assert response.status_code == 200
    assert expense_rows() == before


def test_head_request_for_another_users_expense_returns_404(client):
    """Rules: HEAD follows the GET rules, including the ownership 404."""
    login_new_user(client)
    before = expense_rows()

    response = client.head(delete_url(electricity_bill()["id"]))

    assert response.status_code == 404
    assert expense_rows() == before


def test_confirmation_page_escapes_html_in_the_description(client, seed_user_id):
    """Tests to write: a description containing HTML is shown escaped."""
    expense_id = create_expense(
        seed_user_id, 10.0, "Other", "2026-01-15", "<script>alert(1)</script>"
    )
    login(client)

    html = client.get(delete_url(expense_id)).get_data(as_text=True)

    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html


def test_confirmation_page_extends_base_and_has_no_inline_styles_or_handlers(client):
    """Rules: extends base.html; no inline styles and no new JavaScript."""
    scripts_before = re.findall(
        r"<script\b.*?</script>", client.get("/login").get_data(as_text=True), re.S
    )
    login(client)

    html = client.get(delete_url(electricity_bill()["id"])).get_data(as_text=True)

    assert "Demo User" in html
    assert "Sign out" in html
    assert "style=" not in html
    assert "<style" not in html
    assert re.findall(r"<script\b.*?</script>", html, re.S) == scripts_before
    assert not re.search(r"<[^>]*\son[a-z]+=", html)


# ------------------------------------------------------------------ #
# Deleting (POST)                                                     #
# ------------------------------------------------------------------ #

def test_post_deletes_the_expense_and_redirects_to_profile(client, seed_user_id):
    """Tests to write: a POST redirects to /profile; the profile shows the message."""
    login(client)
    target = electricity_bill()
    others = [row for row in expense_rows() if row["id"] != target["id"]]

    response = client.post(delete_url(target["id"]))

    assert_redirects_to(response, "/profile")
    assert expense_rows() == others
    html = profile_html(client)
    assert MSG_DELETED in html
    assert "Electricity bill" not in html


def test_deleted_message_is_shown_once(client):
    """Definition of done: reloading the profile page does not repeat the message."""
    login(client)
    client.post(delete_url(electricity_bill()["id"]))

    assert MSG_DELETED in profile_html(client)
    assert MSG_DELETED not in profile_html(client)


def test_deleting_the_electricity_bill_updates_the_seed_users_stats(client):
    """Tests to write: ₹5,149.00 to ₹3,299.00, 8 to 7, 6 categories, top Shopping."""
    login(client)
    assert stat_values(profile_html(client)) == ["₹5,149.00", "8", "Bills"]

    client.post(delete_url(electricity_bill()["id"]))

    html = profile_html(client)
    assert stat_values(html) == ["₹3,299.00", "7", "Shopping"]
    assert "Across 6 categories" in html
    # Bills has no expenses left, so it leaves the category breakdown too.
    assert '<span class="profile-breakdown-name">Bills</span>' not in html


def test_deleting_a_users_only_expense_brings_back_the_empty_state(client):
    """Tests to write: deleting a user's only expense gives ₹0.00, 0 and "—"."""
    user_id = login_new_user(client)
    expense_id = create_expense(user_id, 75.0, "Food", "2026-01-15", "Evening chai")

    assert_redirects_to(client.post(delete_url(expense_id)), "/profile")

    html = profile_html(client)
    assert stat_values(html) == ["₹0.00", "0", "—"]
    assert "No expenses yet." in html
    assert expense_rows(user_id) == []


def test_post_deletes_only_the_one_row_and_no_user(client, seed_user_id):
    """Rules: the delete removes exactly one row; it never deletes a user."""
    login(client)
    users_before = user_count()

    client.post(delete_url(electricity_bill()["id"]))

    assert len(expense_rows(seed_user_id)) == 7
    assert user_count() == users_before


def test_posting_the_delete_a_second_time_returns_404(client):
    """Tests to write: posting the delete a second time returns 404."""
    login(client)
    expense_id = electricity_bill()["id"]
    assert_redirects_to(client.post(delete_url(expense_id)), "/profile")
    after_first = expense_rows()

    response = client.post(delete_url(expense_id))

    assert response.status_code == 404
    assert expense_rows() == after_first
    # The first delete's message is still the only one waiting.
    assert profile_html(client).count(MSG_DELETED) == 1


def test_id_and_user_id_in_the_post_body_are_ignored(client, seed_user_id):
    """Tests to write: only the expense in the URL is deleted."""
    other_user_id = login_new_user(client)
    own_id = create_expense(other_user_id, 75.0, "Food", "2026-01-15", "Evening chai")
    seed_before = expense_rows(seed_user_id)
    decoy = electricity_bill()

    response = client.post(
        delete_url(own_id), data={"id": decoy["id"], "user_id": seed_user_id}
    )

    assert_redirects_to(response, "/profile")
    assert expense_rows(other_user_id) == []
    assert expense_rows(seed_user_id) == seed_before


# ------------------------------------------------------------------ #
# Ownership and missing ids                                           #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize("method", ["get", "post"])
def test_another_users_expense_returns_404_and_is_not_deleted(client, method):
    """Tests to write: GET and POST for another user's expense return 404."""
    login_new_user(client)
    before = expense_rows()

    response = request_delete(client, method, electricity_bill()["id"])

    assert response.status_code == 404
    assert expense_rows() == before
    assert "Electricity bill" not in response.get_data(as_text=True)


@pytest.mark.parametrize("method", ["get", "post"])
@pytest.mark.parametrize("expense_id", [MISSING_ID, TOO_LARGE_ID])
def test_an_id_that_does_not_exist_returns_404(client, method, expense_id):
    """Tests to write: a missing id returns 404, including one above 2**63 - 1."""
    login(client)
    before = expense_rows()

    response = request_delete(client, method, expense_id)

    assert response.status_code == 404
    assert expense_rows() == before


def test_missing_and_foreign_expenses_give_the_same_response(client):
    """Rules: the app does not reveal which ids exist."""
    foreign_id = electricity_bill()["id"]
    login_new_user(client)

    foreign = client.post(delete_url(foreign_id))
    missing = client.post(delete_url(MISSING_ID))

    assert foreign.status_code == missing.status_code == 404
    assert foreign.get_data() == missing.get_data()


def test_a_404_does_not_flash_the_deleted_message(client):
    """Rules: nothing is deleted, so no success message is shown afterwards."""
    login(client)

    client.post(delete_url(MISSING_ID))

    assert MSG_DELETED not in profile_html(client)


# ------------------------------------------------------------------ #
# The other expense pages still work                                  #
# ------------------------------------------------------------------ #

def test_add_and_edit_pages_still_render(client):
    """Definition of done: /expenses/add and /expenses/<id>/edit work as before."""
    login(client)

    assert client.get("/expenses/add").status_code == 200
    assert client.get(f"/expenses/{electricity_bill()['id']}/edit").status_code == 200
