"""Unit tests for config.load_config() (Step 10: Prepare for Deployment)."""

import pytest

from config import load_config

DEV_KEY = "dev-only-change-me"
GOOD_KEY = "k" * 64


def production(**extra):
    return {"SPENDLY_ENV": "production", "SECRET_KEY": GOOD_KEY, **extra}


def test_empty_mapping_gives_development_settings():
    assert load_config({}) == {
        "ENV": "development",
        "SECRET_KEY": DEV_KEY,
        "SESSION_COOKIE_SECURE": False,
        "SEED_DEMO_DATA": True,
        "DEBUG": True,
        "PORT": 5001,
    }


def test_development_uses_a_secret_key_from_the_environment():
    assert load_config({"SECRET_KEY": "short"})["SECRET_KEY"] == "short"


def test_production_settings():
    settings = load_config(production())
    assert settings["ENV"] == "production"
    assert settings["SECRET_KEY"] == GOOD_KEY
    assert settings["DEBUG"] is False
    assert settings["SEED_DEMO_DATA"] is False
    assert settings["SESSION_COOKIE_SECURE"] is True


@pytest.mark.parametrize("value", ["Production", "PRODUCTION", " production "])
def test_environment_name_is_case_insensitive(value):
    assert load_config(production(SPENDLY_ENV=value))["ENV"] == "production"


def test_empty_environment_name_means_development():
    assert load_config({"SPENDLY_ENV": ""})["ENV"] == "development"


@pytest.mark.parametrize("value", ["staging", "prod", "dev"])
def test_unknown_environment_is_rejected(value):
    with pytest.raises(RuntimeError, match="SPENDLY_ENV"):
        load_config({"SPENDLY_ENV": value, "SECRET_KEY": GOOD_KEY})


def test_production_without_secret_key_is_rejected():
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        load_config({"SPENDLY_ENV": "production"})


@pytest.mark.parametrize("key", ["", "x" * 31, DEV_KEY])
def test_production_rejects_a_weak_secret_key(key):
    with pytest.raises(RuntimeError, match="SECRET_KEY") as excinfo:
        load_config(production(SECRET_KEY=key))
    if key:
        assert key not in str(excinfo.value)


def test_production_accepts_a_32_character_secret_key():
    assert load_config(production(SECRET_KEY="x" * 32))["SECRET_KEY"] == "x" * 32


def test_port_is_read_as_an_integer():
    assert load_config({"PORT": "8080"})["PORT"] == 8080
    assert load_config(production(PORT="8000"))["PORT"] == 8000


def test_empty_port_means_the_default():
    assert load_config({"PORT": ""})["PORT"] == 5001


@pytest.mark.parametrize("value", ["abc", "0", "70000", "-1", "80.5", "9" * 5000])
def test_bad_port_is_rejected(value):
    with pytest.raises(RuntimeError, match="PORT"):
        load_config({"PORT": value})


def test_the_mapping_is_not_changed():
    environ = production(PORT="8000")
    before = dict(environ)
    load_config(environ)
    assert environ == before


# ------------------------------------------------------------------ #
# Added from the spec's "Configuration" and "Rules for implementation" #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize("value, expected", [("1", 1), ("65535", 65535)])
def test_port_accepts_both_ends_of_the_allowed_range(value, expected):
    """Configuration: PORT is a whole number between 1 and 65535."""
    port = load_config({"PORT": value})["PORT"]
    assert port == expected
    assert isinstance(port, int)


def test_port_just_above_the_allowed_range_is_rejected():
    """Configuration: PORT above 65535 raises RuntimeError naming PORT."""
    with pytest.raises(RuntimeError, match="PORT"):
        load_config({"PORT": "65536"})


def test_load_config_does_not_read_the_process_environment(monkeypatch):
    """Rules: load_config() takes its mapping as an argument and does not
    read os.environ itself."""
    monkeypatch.setenv("SPENDLY_ENV", "production")
    monkeypatch.setenv("SECRET_KEY", GOOD_KEY)
    monkeypatch.setenv("PORT", "9999")
    settings = load_config({})
    assert settings["ENV"] == "development"
    assert settings["SECRET_KEY"] == DEV_KEY
    assert settings["PORT"] == 5001


def test_production_never_has_debug_on_whatever_else_is_set():
    """Rules: debug is never true in production."""
    settings = load_config(production(PORT="8000", DEBUG="1", FLASK_DEBUG="1"))
    assert settings["DEBUG"] is False
