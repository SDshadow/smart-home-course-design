"""Process-local login throttling and account/IP lockout.

The guard is intentionally dependency free so it can be unit tested with an
injected clock. In a multi-worker deployment each worker keeps its own window;
the audit log remains the durable record of failed attempts.
"""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
from math import ceil
from threading import Lock
from time import time

from app.core.config import settings


@dataclass(frozen=True)
class LoginDecision:
    allowed: bool
    retry_after: int = 0
    reason: str = ""

    @property
    def locked(self) -> bool:
        return not self.allowed


class LoginAttemptGuard:
    def __init__(
        self,
        *,
        max_attempts: int = 5,
        window_seconds: int = 300,
        lockout_seconds: int = 300,
        ip_max_attempts: int = 100,
        ip_window_seconds: int = 60,
    ) -> None:
        self.max_attempts = max(1, max_attempts)
        self.window_seconds = max(1, window_seconds)
        self.lockout_seconds = max(1, lockout_seconds)
        self.ip_max_attempts = max(1, ip_max_attempts)
        self.ip_window_seconds = max(1, ip_window_seconds)
        self._lock = Lock()
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._locked_until: dict[str, float] = {}
        self._ip_failures: dict[str, deque[float]] = defaultdict(deque)

    @staticmethod
    def key(username: str, client_ip: str = "") -> str:
        # Lockout follows the account, not the source address, so rotating IPs
        # cannot bypass it. The per-IP window handles spraying across accounts.
        return (username or "").strip().lower() or "anonymous"

    def _prune(self, values: deque[float], now: float, window: int) -> None:
        cutoff = now - window
        while values and values[0] <= cutoff:
            values.popleft()

    def check(self, username: str, client_ip: str, *, now: float | None = None) -> LoginDecision:
        now = time() if now is None else now
        key = self.key(username, client_ip)
        with self._lock:
            locked_until = self._locked_until.get(key)
            if locked_until is not None:
                if locked_until > now:
                    return LoginDecision(
                        False,
                        max(1, ceil(locked_until - now)),
                        "account_locked",
                    )
                self._locked_until.pop(key, None)
                self._failures.pop(key, None)

            ip_values = self._ip_failures[client_ip or "unknown"]
            self._prune(ip_values, now, self.ip_window_seconds)
            if len(ip_values) >= self.ip_max_attempts:
                retry_after = max(
                    1, ceil(self.ip_window_seconds - (now - ip_values[0]))
                )
                return LoginDecision(False, retry_after, "ip_rate_limited")

            return LoginDecision(True)

    def record_failure(
        self, username: str, client_ip: str, *, now: float | None = None
    ) -> LoginDecision:
        now = time() if now is None else now
        key = self.key(username, client_ip)
        with self._lock:
            failures = self._failures[key]
            self._prune(failures, now, self.window_seconds)
            failures.append(now)
            ip_values = self._ip_failures[client_ip or "unknown"]
            self._prune(ip_values, now, self.ip_window_seconds)
            ip_values.append(now)

            if len(failures) >= self.max_attempts:
                self._locked_until[key] = now + self.lockout_seconds
                return LoginDecision(False, self.lockout_seconds, "account_locked")

            if len(ip_values) >= self.ip_max_attempts:
                retry_after = max(
                    1, ceil(self.ip_window_seconds - (now - ip_values[0]))
                )
                return LoginDecision(False, retry_after, "ip_rate_limited")

            return LoginDecision(
                True, max(1, self.max_attempts - len(failures)), "invalid_credentials"
            )

    def record_success(self, username: str, client_ip: str) -> None:
        with self._lock:
            self._failures.pop(self.key(username, client_ip), None)
            self._locked_until.pop(self.key(username, client_ip), None)

    def reset(self) -> None:
        with self._lock:
            self._failures.clear()
            self._locked_until.clear()
            self._ip_failures.clear()


login_guard = LoginAttemptGuard(
    max_attempts=settings.login_max_attempts,
    window_seconds=settings.login_window_seconds,
    lockout_seconds=settings.login_lockout_seconds,
    ip_max_attempts=settings.login_ip_max_attempts,
    ip_window_seconds=settings.login_ip_window_seconds,
)
