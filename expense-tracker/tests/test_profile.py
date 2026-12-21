from database.db import create_user, get_db


def login(client, email="demo@spendly.com", password="demo123"):
    """Sign in through the real login form."""
    return client.post("/login", data={"email": email, "password": password})


def login_new_user(client):
    """Register-equivalent: create a second user with no expenses and sign in."""
    user_id = create_user("Asha Rao", "asha@example.com", "password123")
    login(client, "asha@example.com", "password123")
    return user_id


def profile_html(client):
    response = client.get("/profile")
    assert response.status_code == 200
    return response.get_data(as_text=True)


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
