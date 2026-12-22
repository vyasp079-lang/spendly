"""Route tests for /health, the error pages and the production database
setup (Step 10: Prepare for Deployment)."""

import os
import sqlite3
import subprocess
import sys

import pytest

import app as app_module
import database.db as db
from conftest import login, login_new_user
from database.db import create_expense

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ------------------------------------------------------------------ #
# /health                                                             #
# ------------------------------------------------------------------ #

def test_health_answers_ok_when_signed_out(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_data(as_text=True) == "ok"
    assert response.mimetype == "text/plain"
    assert response.headers.getlist("Set-Cookie") == []


def test_health_answers_ok_when_signed_in(client):
    login(client)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_data(as_text=True) == "ok"
    assert response.headers.getlist("Set-Cookie") == []


def test_health_answers_503_when_the_database_cannot_be_opened(client, monkeypatch):
    def broken():
        raise sqlite3.OperationalError("unable to open /secret/path.db")

    monkeypatch.setattr(app_module, "get_db", broken)
    response = client.get("/health")
    assert response.status_code == 503
    assert response.get_data(as_text=True) == "unavailable"
    assert response.mimetype == "text/plain"


def test_health_rejects_post(client):
    assert client.post("/health").status_code == 405


# ------------------------------------------------------------------ #
# Error pages                                                         #
# ------------------------------------------------------------------ #

def test_unknown_url_shows_the_styled_404_page(client):
    response = client.get("/no-such-page")
    html = response.get_data(as_text=True)
    assert response.status_code == 404
    assert "Page not found" in html
    assert 'href="/"' in html
    # The page extends base.html, so the navbar and footer are there.
    assert "footer" in html


def test_404_page_links_to_profile_only_when_signed_in(client):
    assert 'class="error-link" href="/profile"' not in client.get(
        "/no-such-page"
    ).get_data(as_text=True)
    login(client)
    assert 'class="error-link" href="/profile"' in client.get(
        "/no-such-page"
    ).get_data(as_text=True)


def test_another_users_expense_shows_the_styled_404_page(client, seed_user_id):
    expense_id = create_expense(seed_user_id, 10.0, "Food", "2026-01-01", "Private")
    login_new_user(client)
    response = client.get(f"/expenses/{expense_id}/edit")
    html = response.get_data(as_text=True)
    assert response.status_code == 404
    assert "Page not found" in html
    assert "Private" not in html


def test_missing_expense_shows_the_styled_404_page(client):
    login(client)
    response = client.get("/expenses/999999/edit")
    assert response.status_code == 404
    assert "Page not found" in response.get_data(as_text=True)


def test_a_failing_view_shows_the_styled_500_page(client, app, monkeypatch):
    def broken():
        raise ValueError("secret detail from the traceback")

    monkeypatch.setitem(app.config, "PROPAGATE_EXCEPTIONS", False)
    monkeypatch.setitem(app.view_functions, "landing", broken)
    response = client.get("/")
    html = response.get_data(as_text=True)
    assert response.status_code == 500
    assert "Something went wrong" in html
    assert "secret detail" not in html
    assert "ValueError" not in html
    assert "Traceback" not in html


# ------------------------------------------------------------------ #
# The database in production                                          #
# ------------------------------------------------------------------ #

def run_python(code, **env):
    """Run code in a fresh interpreter, started in the project folder."""
    full_env = {**os.environ, **env}
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=PROJECT_DIR, env=full_env, capture_output=True, text=True,
    )


def test_init_db_alone_creates_no_users(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "fresh.db"))
    db.init_db()
    conn = db.get_db()
    try:
        assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0] == 0
    finally:
        conn.close()


def test_database_path_comes_from_the_environment(tmp_path):
    path = str(tmp_path / "elsewhere.db")
    result = run_python(
        "import database.db as d; print(d.DB_PATH)", DATABASE_PATH=path
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == path


def test_empty_database_path_means_the_default():
    result = run_python(
        "import database.db as d; print(d.DB_PATH)", DATABASE_PATH=""
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == os.path.join(PROJECT_DIR, "expense_tracker.db")


def test_production_app_does_not_seed_the_demo_user(tmp_path):
    path = str(tmp_path / "prod.db")
    result = run_python(
        "import app, database.db as d\n"
        "print(d.get_user_by_email('demo@spendly.com'))\n"
        "print(app.app.config['SESSION_COOKIE_SECURE'], app.settings['DEBUG'])",
        SPENDLY_ENV="production", SECRET_KEY="k" * 64, DATABASE_PATH=path,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == ["None", "True", "False"]
    assert os.path.exists(path)


def test_production_app_refuses_to_start_without_a_secret_key(tmp_path):
    path = str(tmp_path / "prod.db")
    result = run_python(
        "import app", SPENDLY_ENV="production", SECRET_KEY="", DATABASE_PATH=path
    )
    assert result.returncode != 0
    assert "SECRET_KEY" in result.stderr
    # It stops before the database is created.
    assert not os.path.exists(path)


# ------------------------------------------------------------------ #
# Added from the spec: page titles, cookie flags, a full production   #
# run, and the files the step creates                                 #
# ------------------------------------------------------------------ #

import json  # noqa: E402
import re  # noqa: E402

REPO_DIR = os.path.dirname(PROJECT_DIR)
CONFIG_VARIABLES = ("SPENDLY_ENV", "SECRET_KEY", "DATABASE_PATH", "PORT")
START_COMMAND = "waitress-serve --listen=0.0.0.0:$PORT app:app"


def page_title(html):
    match = re.search(r"<title>(.*?)</title>", html, re.S)
    assert match is not None, "the page has no <title>"
    return " ".join(match.group(1).split())


def project_file(name):
    with open(os.path.join(PROJECT_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def run_app_script(code, tmp_path, **env):
    """Run code against a freshly imported app, with none of the Step 10
    variables inherited from the machine and the database in tmp_path."""
    full_env = {k: v for k, v in os.environ.items() if k not in CONFIG_VARIABLES}
    full_env.update(DATABASE_PATH=str(tmp_path / "run.db"), **env)
    result = subprocess.run(
        [sys.executable, "-c", APP_SCRIPT_PRELUDE + code],
        cwd=PROJECT_DIR, env=full_env, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout.strip().splitlines()[-1])


APP_SCRIPT_PRELUDE = r'''
import json, re
import app, database.db as d
c = app.app.test_client()

def token(url):
    html = c.get(url).get_data(as_text=True)
    return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)

def post(url, form_url=None, **data):
    data["csrf_token"] = token(form_url or url)
    return c.post(url, data=data)

def session_cookie(response):
    for header in response.headers.getlist("Set-Cookie"):
        if header.startswith("session="):
            return header
    return ""

def body(response):
    return response.get_data(as_text=True)

out = {}
'''

PRODUCTION_RUN = r'''
out["debug"] = app.settings["DEBUG"]
r = post("/login", email="demo@spendly.com", password="demo123")
out["demo_login_message"] = "Invalid email or password." in body(r)
out["demo_login_location"] = r.headers.get("Location")
out["users_before"] = d.get_db().execute("SELECT COUNT(*) FROM users").fetchone()[0]

out["no_token_status"] = c.post(
    "/login", data={"email": "meera@example.com", "password": "password123"}
).status_code

r = post("/register", name="Meera Iyer", email="meera@example.com",
         password="password123")
out["register"] = [r.status_code, r.headers.get("Location")]
r = post("/login", email="meera@example.com", password="password123")
out["login"] = [r.status_code, r.headers.get("Location")]
out["cookie"] = session_cookie(r)

r = post("/expenses/add", amount="120.00", category="Food", date="2026-01-15",
         description="Chai and samosa")
out["add"] = [r.status_code, r.headers.get("Location")]
out["added_listed"] = "Chai and samosa" in body(c.get("/profile"))
row = d.get_db().execute("SELECT id FROM expenses").fetchone()
url = "/expenses/%d" % row["id"]
r = post(url + "/edit", amount="150.00", category="Food", date="2026-01-15",
         description="Masala dosa")
out["edit"] = [r.status_code, r.headers.get("Location")]
out["edited_listed"] = "Masala dosa" in body(c.get("/profile"))
r = post(url + "/delete")
out["delete"] = [r.status_code, r.headers.get("Location")]
out["rows_left"] = d.get_db().execute("SELECT COUNT(*) FROM expenses").fetchone()[0]

r = c.get("/health")
out["health"] = [r.status_code, body(r)]
r = c.get("/no-such-page")
out["missing"] = [r.status_code, "Page not found" in body(r),
                  "Traceback" in body(r), "Werkzeug" in body(r)]
print(json.dumps(out))
'''

DEVELOPMENT_RUN = r'''
out["settings"] = [app.settings["ENV"], app.settings["DEBUG"],
                   app.settings["PORT"], app.settings["SEED_DEMO_DATA"]]
out["secret_key"] = app.app.secret_key
out["no_token_status"] = c.post(
    "/login", data={"email": "demo@spendly.com", "password": "demo123"}
).status_code
r = post("/login", email="demo@spendly.com", password="demo123")
out["login"] = [r.status_code, r.headers.get("Location")]
out["cookie"] = session_cookie(r)
print(json.dumps(out))
'''


def cookie_flags(header):
    return {part.strip().lower() for part in header.split(";")[1:]}


@pytest.fixture(scope="module")
def production_run(tmp_path_factory):
    """One production-mode run of the app in its own interpreter."""
    return run_app_script(
        PRODUCTION_RUN, tmp_path_factory.mktemp("production"),
        SPENDLY_ENV="production", SECRET_KEY="s" * 64, PORT="8000",
    )


@pytest.fixture(scope="module")
def development_run(tmp_path_factory):
    """One run of the app with no Step 10 variable set but DATABASE_PATH."""
    return run_app_script(DEVELOPMENT_RUN, tmp_path_factory.mktemp("development"))


# ---- /health and the error pages ---------------------------------- #

def test_health_is_plain_text_when_signed_in(client):
    """Tests to write: /health has content type text/plain signed in too."""
    login(client)
    assert client.get("/health").mimetype == "text/plain"


def test_404_page_has_the_spec_title(client):
    """Templates: 404.html has the title "Page not found — Spendly"."""
    html = client.get("/no-such-page").get_data(as_text=True)
    assert page_title(html) == "Page not found — Spendly"


def test_404_page_has_the_navbar(client):
    """Definition of done: the styled 404 page has the navbar and footer."""
    html = client.get("/no-such-page").get_data(as_text=True)
    assert "Sign in" in html
    assert "Get started" in html


def test_404_page_is_the_same_for_a_missing_and_a_foreign_expense(
    client, seed_user_id
):
    """Rules: the 404 page is the same for an id that does not exist and for
    another user's expense."""
    expense_id = create_expense(seed_user_id, 450.0, "Food", "2026-01-01", "Thali")
    login_new_user(client)
    foreign = client.get(f"/expenses/{expense_id}/edit")
    missing = client.get("/expenses/999999/edit")
    assert foreign.status_code == missing.status_code == 404
    assert foreign.get_data(as_text=True) == missing.get_data(as_text=True)


@pytest.mark.parametrize("action", ["edit", "delete"])
def test_posting_to_a_missing_expense_shows_the_styled_404_page(client, action):
    """Files to change: every existing abort(404) shows the styled page."""
    login(client)
    response = client.post(f"/expenses/999999/{action}", data={
        "amount": "120.00", "category": "Food", "date": "2026-01-15",
        "description": "Chai",
    })
    assert response.status_code == 404
    assert "Page not found" in response.get_data(as_text=True)


def test_500_page_has_the_spec_title_and_a_link_home(client, app, monkeypatch):
    """Templates: 500.html has the title "Something went wrong — Spendly"
    and a link to the landing page."""
    def broken():
        raise RuntimeError("database password is hunter2")

    monkeypatch.setitem(app.config, "PROPAGATE_EXCEPTIONS", False)
    monkeypatch.setitem(app.view_functions, "terms", broken)
    response = client.get("/terms")
    html = response.get_data(as_text=True)
    assert response.status_code == 500
    assert page_title(html) == "Something went wrong — Spendly"
    assert 'href="/"' in html
    assert "hunter2" not in html
    assert "RuntimeError" not in html


# ---- The session cookie ------------------------------------------- #

def test_development_session_cookie_is_httponly_and_lax_but_not_secure(client):
    """Files to change: SESSION_COOKIE_HTTPONLY and SameSite=Lax are set;
    SESSION_COOKIE_SECURE is true only in production."""
    response = login(client)
    cookies = [
        header for header in response.headers.getlist("Set-Cookie")
        if header.startswith("session=")
    ]
    assert len(cookies) == 1
    flags = cookie_flags(cookies[0])
    assert "httponly" in flags
    assert "samesite=lax" in flags
    assert "secure" not in flags


def test_production_session_cookie_is_secure_httponly_and_lax(production_run):
    """Definition of done: in production the session cookie's Set-Cookie
    header carries Secure, HttpOnly and SameSite=Lax."""
    flags = cookie_flags(production_run["cookie"])
    assert {"secure", "httponly", "samesite=lax"} <= flags


# ---- A production run --------------------------------------------- #

def test_production_demo_login_fails(production_run):
    """Definition of done: in production, signing in as the demo user fails
    with "Invalid email or password." and no user exists."""
    assert production_run["users_before"] == 0
    assert production_run["demo_login_message"] is True
    assert production_run["demo_login_location"] is None


def test_production_register_login_and_expense_forms_work(production_run):
    """Definition of done: in production, registering, signing in, and
    adding, editing and deleting an expense all work."""
    status, location = production_run["register"]
    assert status == 302 and location.endswith("/login")
    for step in ("login", "add", "edit", "delete"):
        status, location = production_run[step]
        assert status == 302 and location.endswith("/profile"), step
    assert production_run["added_listed"] is True
    assert production_run["edited_listed"] is True
    assert production_run["rows_left"] == 0


def test_production_checks_csrf_tokens(production_run):
    """Rules: CSRF protection is on in production."""
    assert production_run["no_token_status"] == 400


def test_production_health_and_error_page(production_run):
    """Definition of done: /health shows ok, and no page shows the Werkzeug
    debugger or a traceback in production."""
    assert production_run["debug"] is False
    assert production_run["health"] == [200, "ok"]
    assert production_run["missing"] == [404, True, False, False]


@pytest.mark.parametrize("key", ["dev-only-change-me", "x" * 31])
def test_production_app_refuses_a_weak_secret_key(tmp_path, key):
    """Definition of done / Rules: production with the development fallback
    key (or a short one) fails to import, names SECRET_KEY, and never prints
    the key."""
    path = str(tmp_path / "prod.db")
    result = run_python(
        "import app", SPENDLY_ENV="production", SECRET_KEY=key, DATABASE_PATH=path
    )
    assert result.returncode != 0
    assert "RuntimeError" in result.stderr
    assert "SECRET_KEY" in result.stderr
    if key != "dev-only-change-me":
        assert key not in result.stderr
    assert not os.path.exists(path)


# ---- Development stays the default -------------------------------- #

def test_development_is_the_default(development_run):
    """Rules: with no environment variables set the app runs in development:
    port 5001, debug on, demo user seeded, fallback secret key."""
    assert development_run["settings"] == ["development", True, 5001, True]
    assert development_run["secret_key"] == "dev-only-change-me"


def test_development_demo_login_works(development_run):
    """Definition of done: with no environment variables set, signing in as
    demo@spendly.com / demo123 works as before."""
    status, location = development_run["login"]
    assert status == 302 and location.endswith("/profile")


def test_development_checks_csrf_tokens(development_run):
    """Rules: CSRF protection is on in development; only the test fixture
    turns it off."""
    assert development_run["no_token_status"] == 400


# ---- Files the step creates or changes ---------------------------- #

def test_procfile_is_the_one_line_start_command():
    """Files to create: Procfile holds one line, the waitress start command."""
    lines = [line for line in project_file("Procfile").splitlines() if line.strip()]
    assert lines == ["web: " + START_COMMAND]


@pytest.mark.parametrize("package", ["waitress", "Flask-WTF"])
def test_new_dependency_is_pinned(package):
    """New dependencies: waitress and Flask-WTF are pinned in
    requirements.txt."""
    assert re.search(
        rf"^{re.escape(package)}==\d[\w.]*\s*$",
        project_file("requirements.txt"), re.M | re.I,
    )


@pytest.mark.parametrize("package", ["python-dotenv", "flask-talisman", "gunicorn"])
def test_no_other_new_package_is_required(package):
    """New dependencies: no python-dotenv and no Flask-Talisman; waitress is
    the production server, not gunicorn."""
    assert package not in project_file("requirements.txt").lower()


def test_gitignore_ignores_database_files():
    """Files to change: .gitignore has *.db."""
    lines = [line.strip() for line in project_file(".gitignore").splitlines()]
    assert "*.db" in lines


def test_no_database_file_is_tracked():
    """Definition of done: git ls-files lists no .db file."""
    result = subprocess.run(
        ["git", "ls-files"], cwd=REPO_DIR, capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    assert [name for name in result.stdout.splitlines() if name.endswith(".db")] == []


@pytest.mark.parametrize("variable", CONFIG_VARIABLES)
def test_readme_lists_every_environment_variable(variable):
    """Definition of done: README.md lists every environment variable."""
    assert variable in project_file("README.md")


@pytest.mark.parametrize("text", [
    START_COMMAND,
    'python -c "import secrets; print(secrets.token_hex(32))"',
    "expense-tracker/",
    "python app.py",
])
def test_readme_gives_the_commands_and_the_root_directory(text):
    """Files to create: README.md covers running locally, generating a
    secret key, the start command and the host's root directory."""
    assert text in project_file("README.md")


def test_readme_gives_the_sqlite_persistence_caveat():
    """Rules: the README says data is lost on redeploy without a persistent
    disk, and that DATABASE_PATH should point at a persistent volume."""
    readme = project_file("README.md").lower()
    assert "sqlite" in readme
    assert "persistent" in readme
    assert "redeploy" in readme
    assert "lost" in readme


def test_stylesheet_has_an_error_pages_section():
    """Files to change: style.css has an "Error pages" section whose rules
    use the error- prefix."""
    css = project_file(os.path.join("static", "css", "style.css"))
    assert "Error pages" in css
    assert re.search(r"^\.error-[\w-]+", css, re.M)


def test_claude_md_describes_step_10():
    """Definition of done: CLAUDE.md describes Step 10."""
    with open(os.path.join(REPO_DIR, "CLAUDE.md"), encoding="utf-8") as handle:
        text = handle.read()
    for word in ("config.py", "SPENDLY_ENV", "/health", "CSRF", "waitress",
                 "test_config.py", "test_deployment.py", "test_csrf.py"):
        assert word in text, word
