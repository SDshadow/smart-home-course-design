import os
import time
from pathlib import Path

import pytest

# Configure the app before it is imported by test modules.
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./test_smart_home.db")
os.environ.setdefault("SIMULATOR_ENABLED", "false")
os.environ.setdefault("SIMULATOR_FAILURE_RATE", "0")
os.environ.setdefault("AUTOMATION_ENABLED", "false")
os.environ.setdefault("VACUUM_ENABLED", "false")
os.environ.setdefault("JWT_SECRET", "test-secret-0123456789abcdef0123456789abcdef")


def _remove_db(path: Path) -> None:
    """Remove the SQLite file, tolerating short-lived Windows locks.

    Test clients can still hold the file for a moment after the last test
    finishes; retrying keeps the suite deterministic without hiding real
    failures.
    """
    for attempt in range(20):
        try:
            path.unlink(missing_ok=True)
            return
        except PermissionError:
            if attempt == 19:
                return
            time.sleep(0.1)


@pytest.fixture(scope="session", autouse=True)
def clean_test_db():
    path = Path("test_smart_home.db")
    _remove_db(path)
    yield
    _remove_db(path)
