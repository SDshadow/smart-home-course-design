from fastapi.testclient import TestClient

from app.core.login_guard import LoginAttemptGuard, login_guard
from app.main import app


def test_guard_locks_after_threshold_and_unlocks_after_window():
    guard = LoginAttemptGuard(
        max_attempts=3,
        window_seconds=60,
        lockout_seconds=120,
        ip_max_attempts=100,
        ip_window_seconds=60,
    )
    assert guard.check("alice", "1.2.3.4", now=0).allowed

    assert guard.record_failure("alice", "1.2.3.4", now=1).allowed
    assert guard.record_failure("alice", "1.2.3.4", now=2).allowed
    locked = guard.record_failure("alice", "1.2.3.4", now=3)
    assert locked.locked is True
    assert locked.reason == "account_locked"
    assert locked.retry_after == 120

    blocked = guard.check("alice", "1.2.3.4", now=60)
    assert blocked.locked is True
    assert blocked.retry_after == 63

    # Rotating the source IP does not bypass the account lock.
    assert guard.check("alice", "9.9.9.9", now=60).locked is True

    assert guard.check("alice", "1.2.3.4", now=123).allowed
    # The failure window was cleared when the lock expired.
    assert guard.record_failure("alice", "1.2.3.4", now=123).allowed

    guard.record_success("alice", "1.2.3.4")
    assert guard.record_failure("alice", "1.2.3.4", now=124).allowed


def test_guard_prunes_window_and_limits_ip_attempts():
    guard = LoginAttemptGuard(
        max_attempts=3,
        window_seconds=60,
        lockout_seconds=120,
        ip_max_attempts=2,
        ip_window_seconds=30,
    )
    assert guard.record_failure("a", "9.9.9.9", now=0).allowed
    second = guard.record_failure("b", "9.9.9.9", now=1)
    assert second.locked is True
    assert second.reason == "ip_rate_limited"
    limited = guard.check("c", "9.9.9.9", now=2)
    assert limited.locked is True
    assert limited.reason == "ip_rate_limited"
    assert limited.retry_after == 28

    # A different IP is unaffected.
    assert guard.check("a", "8.8.8.8", now=2).allowed

    # Sliding window: old failures no longer count.
    guard2 = LoginAttemptGuard(max_attempts=2, window_seconds=10, lockout_seconds=60)
    guard2.record_failure("alice", "1.1.1.1", now=0)
    assert guard2.record_failure("alice", "1.1.1.1", now=11).allowed
    assert guard2.check("alice", "1.1.1.1", now=11).allowed


def test_login_endpoint_audits_failures_and_returns_429_when_locked():
    login_guard.reset()
    try:
        with TestClient(app) as client:
            admin_login = client.post(
                "/api/auth/login", json={"username": "admin", "password": "admin123"}
            )
            admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

            statuses = []
            for _ in range(5):
                response = client.post(
                    "/api/auth/login",
                    json={"username": "lockout_probe", "password": "wrong-password"},
                )
                statuses.append(response.status_code)
            assert statuses == [401, 401, 401, 401, 429]
            assert int(response.headers["Retry-After"]) > 0

            blocked = client.post(
                "/api/auth/login",
                json={"username": "lockout_probe", "password": "wrong-password"},
            )
            assert blocked.status_code == 429

            # A correct password for a different account still works.
            ok = client.post(
                "/api/auth/login", json={"username": "member", "password": "member123"}
            )
            assert ok.status_code == 200

            failed_logs = client.get(
                "/api/audit?action=auth.login.failed", headers=admin_headers
            ).json()
            locked_logs = client.get(
                "/api/audit?action=auth.login.locked", headers=admin_headers
            ).json()
            blocked_logs = client.get(
                "/api/audit?action=auth.login.blocked", headers=admin_headers
            ).json()
            assert failed_logs["total"] == 4
            assert locked_logs["total"] == 1
            assert blocked_logs["total"] == 1
    finally:
        login_guard.reset()
