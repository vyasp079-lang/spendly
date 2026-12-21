import os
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


@pytest.fixture(autouse=True)
def test_db(tmp_path, monkeypatch):
    """Give every test its own freshly seeded database file."""
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    db.seed_db()


@pytest.fixture
def app():
    """The Flask app, as pytest-flask expects it (it supplies `client`)."""
    flask_app.config.update(TESTING=True)
    return flask_app


@pytest.fixture
def seed_user_id():
    """Id of the seeded demo user, who owns the eight sample expenses."""
    return db.get_user_by_email("demo@spendly.com")["id"]


@pytest.fixture
def empty_user_id():
    """Id of a second user who has no expenses."""
    return db.create_user("Asha Rao", "asha@example.com", "password123")
