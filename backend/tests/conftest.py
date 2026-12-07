import os
from pathlib import Path

import pytest

# Configure the app before it is imported by test modules.
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./test_smart_home.db")
os.environ.setdefault("SIMULATOR_ENABLED", "false")
os.environ.setdefault("SIMULATOR_FAILURE_RATE", "0")
os.environ.setdefault("AUTOMATION_ENABLED", "false")
os.environ.setdefault("JWT_SECRET", "test-secret-0123456789abcdef0123456789abcdef")


@pytest.fixture(scope="session", autouse=True)
def clean_test_db():
    path = Path("test_smart_home.db")
    path.unlink(missing_ok=True)
    yield
    path.unlink(missing_ok=True)
