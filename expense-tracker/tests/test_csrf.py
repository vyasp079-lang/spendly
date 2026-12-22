"""Route tests for CSRF protection (Step 10: Prepare for Deployment).

conftest.py turns CSRF off for every other test module; the csrf_on fixture
turns it back on here.
"""

import re

import pytest
from flask import g

import database.db as db
from conftest import assert_redirects_to, expense_rows, login, profile_html

MSG_REJECTED = "Request not accepted"
NEW_EXPENSE = {
    "amount": "42.50", "category": "Food", "date": "2026-01-15",
    "description": "CSRF test lunch",
}


@pytest.fixture
def csrf_on(app, monkeypatch):
    monkeypatch.setitem(app.config, "WTF_CSRF_ENABLED", True)


def token_from(client, url):
    """The csrf_token value in the form on this page."""
    # pytest-flask keeps one app context open for the whole test, so Flask-WTF's
    # per-request cache of the token in `g` would outlive the request. A real
    # request starts with an empty `g`; do the same here.
    g.pop("csrf_token", None)
    response = client.get(url)
    assert response.status_code == 200
    match = re.search(
        r'<input type="hidden" name="csrf_token" value="([^"]+)">',
        response.get_data(as_text=True),
    )
    assert match is not None, f"no csrf_token input on {url}"
    return match.group(1)


def login_with_token(client):
    token = token_from(client, "/login")
    response = client.post("/login", data={
        "email": "demo@spendly.com", "password": "demo123", "csrf_token": token,
    })
    assert_redirects_to(response, "/profile")


def assert_rejected(response):
    assert response.status_code == 400
    assert MSG_REJECTED in response.get_data(as_text=True)


def first_expense_id(seed_user_id):
    return expense_rows(seed_user_id)[0]["id"]


# ------------------------------------------------------------------ #
# Every form carries a token                                          #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize("url", ["/login", "/register"])
def test_public_forms_render_a_token(client, csrf_on, url):
    assert token_from(client, url)


def test_expense_forms_render_a_token(client, csrf_on, seed_user_id):
    login_with_token(client)
    expense_id = first_expense_id(seed_user_id)
    for url in (
        "/expenses/add",
        f"/expenses/{expense_id}/edit",
        f"/expenses/{expense_id}/delete",
    ):
        assert token_from(client, url)


# ------------------------------------------------------------------ #
# A POST without a token is rejected and changes nothing              #
# ------------------------------------------------------------------ #

def test_register_without_token_creates_no_user(client, csrf_on):
    response = client.post("/register", data={
        "name": "Asha Rao", "email": "asha@example.com", "password": "password123",
    })
    assert_rejected(response)
    assert db.get_user_by_email("asha@example.com") is None


def test_login_without_token_starts_no_session(client, csrf_on):
    response = client.post(
        "/login", data={"email": "demo@spendly.com", "password": "demo123"}
    )
    assert_rejected(response)
    with client.session_transaction() as session:
        assert "user_id" not in session
    assert_redirects_to(client.get("/profile"), "/login")


def test_add_expense_without_token_adds_no_row(client, csrf_on):
    login_with_token(client)
    before = expense_rows()
    assert_rejected(client.post("/expenses/add", data=NEW_EXPENSE))
    assert expense_rows() == before


def test_edit_expense_without_token_changes_nothing(client, csrf_on, seed_user_id):
    login_with_token(client)
    before = expense_rows()
    response = client.post(
        f"/expenses/{first_expense_id(seed_user_id)}/edit", data=NEW_EXPENSE
    )
    assert_rejected(response)
    assert expense_rows() == before


def test_delete_expense_without_token_deletes_nothing(client, csrf_on, seed_user_id):
    login_with_token(client)
    before = expense_rows()
    assert_rejected(client.post(f"/expenses/{first_expense_id(seed_user_id)}/delete"))
    assert expense_rows() == before


def test_wrong_token_is_rejected(client, csrf_on):
    login_with_token(client)
    token_from(client, "/expenses/add")
    before = expense_rows()
    response = client.post(
        "/expenses/add", data={**NEW_EXPENSE, "csrf_token": "not-the-token"}
    )
    assert_rejected(response)
    assert expense_rows() == before


def test_token_from_another_session_is_rejected(client, app, csrf_on):
    other_token = token_from(app.test_client(), "/login")
    token_from(client, "/login")
    response = client.post("/login", data={
        "email": "demo@spendly.com", "password": "demo123",
        "csrf_token": other_token,
    })
    assert_rejected(response)


def test_rejected_page_is_the_styled_one(client, csrf_on):
    html = client.post("/login", data={}).get_data(as_text=True)
    assert MSG_REJECTED in html
    assert 'href="/"' in html
    assert "footer" in html
    assert "CSRF" not in html


# ------------------------------------------------------------------ #
# A POST with the form's token works as before                        #
# ------------------------------------------------------------------ #

def test_register_with_token_works(client, csrf_on):
    token = token_from(client, "/register")
    response = client.post("/register", data={
        "name": "Asha Rao", "email": "asha@example.com",
        "password": "password123", "csrf_token": token,
    })
    assert_redirects_to(response, "/login")
    assert db.get_user_by_email("asha@example.com") is not None


def test_login_with_token_works(client, csrf_on):
    login_with_token(client)
    assert "Demo User" in profile_html(client)


def test_add_expense_with_token_works(client, csrf_on, seed_user_id):
    login_with_token(client)
    count = len(expense_rows(seed_user_id))
    token = token_from(client, "/expenses/add")
    response = client.post("/expenses/add", data={**NEW_EXPENSE, "csrf_token": token})
    assert_redirects_to(response, "/profile")
    assert "Expense added." in profile_html(client)
    assert len(expense_rows(seed_user_id)) == count + 1


def test_edit_expense_with_token_works(client, csrf_on, seed_user_id):
    login_with_token(client)
    expense_id = first_expense_id(seed_user_id)
    token = token_from(client, f"/expenses/{expense_id}/edit")
    response = client.post(
        f"/expenses/{expense_id}/edit", data={**NEW_EXPENSE, "csrf_token": token}
    )
    assert_redirects_to(response, "/profile")
    assert "Expense updated." in profile_html(client)
    row = next(r for r in expense_rows(seed_user_id) if r["id"] == expense_id)
    assert row["description"] == "CSRF test lunch"


def test_delete_expense_with_token_works(client, csrf_on, seed_user_id):
    login_with_token(client)
    expense_id = first_expense_id(seed_user_id)
    token = token_from(client, f"/expenses/{expense_id}/delete")
    response = client.post(
        f"/expenses/{expense_id}/delete", data={"csrf_token": token}
    )
    assert_redirects_to(response, "/profile")
    assert "Expense deleted." in profile_html(client)
    assert expense_id not in [r["id"] for r in expense_rows(seed_user_id)]


# ------------------------------------------------------------------ #
# What needs no token                                                 #
# ------------------------------------------------------------------ #

def test_get_requests_need_no_token(client, csrf_on):
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200
    login_with_token(client)
    assert client.get("/profile").status_code == 200


def test_with_csrf_off_a_post_without_token_still_works(client):
    # The conftest default, which keeps the other test modules valid.
    assert_redirects_to(login(client), "/profile")


# ------------------------------------------------------------------ #
# Added from the spec's "CSRF protection" and "Rules for              #
# implementation" sections                                            #
# ------------------------------------------------------------------ #

SPEC_POST_URLS = {
    "/register", "/login", "/expenses/add", "/expenses/1/edit",
    "/expenses/1/delete",
}


def test_no_post_route_is_exempt_from_the_check(client, app, csrf_on):
    """Rules: no view is exempted, and the check runs before the view (a
    signed-out POST answers 400, not the view's redirect to /login)."""
    urls = {
        re.sub(r"<[^>]+>", "1", rule.rule)
        for rule in app.url_map.iter_rules()
        if "POST" in rule.methods
    }
    assert SPEC_POST_URLS <= urls
    for url in sorted(urls):
        response = client.post(url, data={})
        assert response.status_code == 400, url
        assert MSG_REJECTED in response.get_data(as_text=True), url


@pytest.mark.parametrize("action", ["edit", "delete"])
def test_check_runs_before_the_expense_is_looked_up(client, csrf_on, action):
    """Rules: the CSRF check runs before the view, so a POST without a token
    to an expense that does not exist answers 400, not the view's 404."""
    login_with_token(client)
    before = expense_rows()
    assert_rejected(client.post(f"/expenses/999999/{action}", data=NEW_EXPENSE))
    assert expense_rows() == before


@pytest.mark.parametrize("path", ["/register", "/login", "edit", "delete"])
def test_wrong_token_is_rejected_on_every_form(client, csrf_on, seed_user_id, path):
    """CSRF protection: a POST with a wrong token answers 400 and changes
    nothing, on each form (the add form is covered above)."""
    if path.startswith("/"):
        url = path
        token_from(client, url)
    else:
        login_with_token(client)
        url = f"/expenses/{first_expense_id(seed_user_id)}/{path}"
        token_from(client, url)
    before = expense_rows()
    response = client.post(url, data={
        **NEW_EXPENSE, "name": "Asha Rao", "email": "asha@example.com",
        "password": "password123", "csrf_token": "not-the-token",
    })
    assert_rejected(response)
    assert expense_rows() == before
    assert db.get_user_by_email("asha@example.com") is None


def test_expired_token_is_rejected(client, csrf_on, monkeypatch):
    """CSRF protection: a POST with an expired token answers 400 and adds
    no expense."""
    import time

    login_with_token(client)
    token = token_from(client, "/expenses/add")
    before = expense_rows()
    real_time = time.time
    # A week later, the token taken from the form is long out of date.
    with monkeypatch.context() as patch:
        patch.setattr(time, "time", lambda: real_time() + 7 * 24 * 3600)
        response = client.post(
            "/expenses/add", data={**NEW_EXPENSE, "csrf_token": token}
        )
    assert_rejected(response)
    assert expense_rows() == before


def test_rejected_page_has_the_spec_title(client, csrf_on):
    """Templates: 400.html has the title "Request not accepted — Spendly"."""
    html = client.post("/login", data={}).get_data(as_text=True)
    title = re.search(r"<title>(.*?)</title>", html, re.S).group(1)
    assert " ".join(title.split()) == "Request not accepted — Spendly"


def test_logout_stays_a_get_link_that_needs_no_token(client, csrf_on):
    """CSRF protection: /logout stays a GET and carries no token."""
    login_with_token(client)
    assert_redirects_to(client.get("/logout"), "/login")
    assert_redirects_to(client.get("/profile"), "/login")
