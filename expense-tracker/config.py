"""Settings read from environment variables (Step 10).

load_config() is a pure function: it takes the mapping to read (the app
passes os.environ) and returns a dict, so it can be tested without
re-importing app.py.
"""

DEV_SECRET_KEY = "dev-only-change-me"
DEFAULT_PORT = 5001
MIN_SECRET_KEY_LENGTH = 32
ENVIRONMENTS = ("development", "production")


def load_config(environ):
    """Return the app's settings, or raise RuntimeError naming the bad variable."""
    env = (environ.get("SPENDLY_ENV") or "development").strip().lower()
    if env not in ENVIRONMENTS:
        raise RuntimeError(
            "SPENDLY_ENV must be 'development' or 'production'."
        )
    production = env == "production"

    secret_key = environ.get("SECRET_KEY") or ""
    if production:
        # The messages never include the key itself.
        if not secret_key:
            raise RuntimeError("SECRET_KEY must be set when SPENDLY_ENV=production.")
        if secret_key == DEV_SECRET_KEY:
            raise RuntimeError(
                "SECRET_KEY is the development fallback; set a real one in production."
            )
        if len(secret_key) < MIN_SECRET_KEY_LENGTH:
            raise RuntimeError(
                f"SECRET_KEY must be at least {MIN_SECRET_KEY_LENGTH} characters long."
            )
    elif not secret_key:
        secret_key = DEV_SECRET_KEY

    return {
        "ENV": env,
        "SECRET_KEY": secret_key,
        "SESSION_COOKIE_SECURE": production,
        "SEED_DEMO_DATA": not production,
        "DEBUG": not production,
        "PORT": _parse_port(environ.get("PORT")),
    }


def _parse_port(value):
    if value is None or str(value).strip() == "":
        return DEFAULT_PORT
    text = str(value).strip()
    # isdecimal() rejects signs, decimals and exotic digits that int() accepts.
    if not (text.isascii() and text.isdecimal() and len(text) <= 5) or not 1 <= int(text) <= 65535:
        raise RuntimeError("PORT must be a whole number between 1 and 65535.")
    return int(text)
