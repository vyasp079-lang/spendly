import os
import re
import sys
import tempfile

import pytest

# Make `import app` and `import database` work wherever pytest is started from.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import database.db as db  # noqa: E402

# app.py runs init_db() and seed_db() when it is imported. Point the database
# at a throwaway file first, so the tests never touch the real expense_tracker.db.
db.DB_PATH = os.path.join(tempfile.mkdtemp(prefix="spendly-tests-"), "import.db")

from app import app as flask_app  # noqa: E402


def expense_rows(user_id=None):
    """Every expenses row, or only one user's, as dicts in id order.

    A plain helper, not a fixture: test modules import it from conftest.
    """
    conn = db.get_db()
    try:
        if user_id is None:
            rows = conn.execute("SELECT * FROM expenses ORDER BY id").fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM expenses WHERE user_id = ? ORDER BY id", (user_id,)
            ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


# Plain helpers shared by the route tests; like expense_rows(), test modules
# import them from conftest.

def login(client, email="demo@spendly.com", password="demo123"):
    """Sign in through the real login form."""
    return client.post("/login", data={"email": email, "password": password})


def login_new_user(client):
    """Create a second user with no expenses and sign in as them."""
    user_id = db.create_user("Asha Rao", "asha@example.com", "password123")
    login(client, "asha@example.com", "password123")
    return user_id


def profile_html(client):
    response = client.get("/profile")
    assert response.status_code == 200
    return response.get_data(as_text=True)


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


def assert_redirects_to(response, path):
    assert response.status_code == 302
    assert response.headers["Location"].endswith(path)


@pytest.fixture(autouse=True)
def test_db(tmp_path, monkeypatch):
    """Give every test its own freshly seeded database file."""
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    db.seed_db()


@pytest.fixture
def app():
    """The Flask app, as pytest-flask expects it (it supplies `client`)."""
    # CSRF is off by default so tests can post forms directly; test_csrf.py
    # turns it back on.
    flask_app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    return flask_app


@pytest.fixture
def seed_user_id():
    """Id of the seeded demo user, who owns the eight sample expenses."""
    return db.get_user_by_email("demo@spendly.com")["id"]


@pytest.fixture
def empty_user_id():
    """Id of a second user who has no expenses."""
    return db.create_user("Asha Rao", "asha@example.com", "password123")
