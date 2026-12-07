"""Role based access control for the smart home API.

The matrix is intentionally small and explicit so it can be documented and
tested as data instead of scattering role string comparisons across routes.
"""

from collections.abc import Iterable

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "admin": frozenset({"view", "control", "edit", "admin"}),
    "member": frozenset({"view", "control", "edit"}),
    "guest": frozenset({"view"}),
}

ROLE_LABELS = {
    "admin": "管理员",
    "member": "成员",
    "guest": "访客",
}


def permissions_for(role: str | None) -> list[str]:
    """Return a stable, documented permission list for a role."""

    return sorted(ROLE_PERMISSIONS.get(role or "", ROLE_PERMISSIONS["guest"]))


def role_has_permission(role: str | None, permission: str) -> bool:
    return permission in ROLE_PERMISSIONS.get(
        role or "", ROLE_PERMISSIONS["guest"]
    )


def roles_with_permission(permission: str) -> Iterable[str]:
    return [
        role for role, permissions in ROLE_PERMISSIONS.items() if permission in permissions
    ]
