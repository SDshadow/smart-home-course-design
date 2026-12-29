from fastapi.testclient import TestClient

from app.data.models import AutomationRule
from app.data.repositories import LegacyAutomationRepository
from app.main import app


def test_legacy_rules_and_v2_automations_do_not_collide():
    """Regression: duplicate AutomationRepository class hid legacy E1 rules."""
    with TestClient(app) as client:
        login = client.post(
            "/api/auth/login",
            json={"username": "admin", "password": "admin123"},
        )
        assert login.status_code == 200
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        legacy = client.get("/api/automations", headers=headers)
        assert legacy.status_code == 200
        assert legacy.json()
        assert all("condition" in item and "priority" in item for item in legacy.json())

        v2 = client.get("/api/automation", headers=headers)
        assert v2.status_code == 200
        assert v2.json()
        assert all("trigger" in item for item in v2.json())


def test_legacy_repository_queries_automation_rules():
    assert LegacyAutomationRepository.__name__ == "LegacyAutomationRepository"
    repo = LegacyAutomationRepository(None)
    assert repo.session is None
    assert AutomationRule.__tablename__ == "automation_rules"
