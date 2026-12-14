"""
Point the app at a throwaway local database before it is imported.

``app.database.connection`` reads ``DATABASE_URL`` once, at import time, so
this has to run first. Nothing here is a real secret: the signing key is
generated fresh for each run and never written anywhere.
"""

import os
import secrets
import tempfile
from pathlib import Path


def prepare(database_path: Path = None, *, for_test_client: bool = False) -> Path:
    """
    Set the environment for a demo run and return the database file's path.

    ``for_test_client`` switches on the same allowance the test suite uses,
    so the in-process walkthrough is not rate-limited as if it were a flood
    of traffic from one address.
    """
    if "app.database.connection" in __import__("sys").modules:
        raise RuntimeError(
            "demo.environment.prepare() must run before anything imports the app"
        )

    if database_path is None:
        database_path = Path(tempfile.mkdtemp(prefix="mew-demo-")) / "demo.db"

    os.environ["DATABASE_URL"] = f"sqlite:///{database_path}"
    os.environ["SECRET_KEY"] = secrets.token_urlsafe(48)
    os.environ.setdefault("ENVIRONMENT", "development")
    # The walkthrough tells its own story; the app's request log would bury it.
    os.environ.setdefault("LOG_LEVEL", "WARNING")
    # Nothing leaves this computer: no email, no text messages.
    os.environ["EMAIL_ENABLED"] = "False"
    os.environ["SMS_ENABLED"] = "False"
    os.environ["WHATSAPP_ENABLED"] = "False"
    if for_test_client:
        os.environ["TESTING"] = "true"
        os.environ["TESTING_SKIP_STRICT_RATE_LIMIT"] = "true"
    return database_path


def refuse_a_real_database() -> None:
    """The demo writes fictional people into whatever database it is given."""
    url = os.environ.get("DATABASE_URL", "")
    if not url.startswith("sqlite"):
        raise SystemExit(
            "The demo only runs against a local SQLite file. "
            "DATABASE_URL points somewhere else, so nothing was changed."
        )
