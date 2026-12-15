from typing import Any

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    id: int
    username: str
    display_name: str
    role: str
    permissions: list[str] = Field(default_factory=list)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ApiTokenCreateRequest(BaseModel):
    name: str = Field(default="API Token", min_length=1, max_length=64)
    expiresInDays: int | None = Field(default=None, ge=0, le=3650)


class FloorplanSaveRequest(BaseModel):
    revision: int = Field(ge=0)
    data: dict[str, Any]


class ObjectPatchRequest(BaseModel):
    updates: dict[str, Any]


class CommandRequest(BaseModel):
    capability: str
    value: Any
    requestId: str | None = None


class SceneCreateRequest(BaseModel):
    key: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=64)
    icon: str = "sparkles"
    description: str = ""
    priority: int = 50
    cooldown_s: int = 0
    actions: list[dict[str, Any]] = Field(default_factory=list)


class SceneToggleRequest(BaseModel):
    enabled: bool


class RuleToggleRequest(BaseModel):
    enabled: bool


class SettingUpdateRequest(BaseModel):
    value: Any


class NLRequest(BaseModel):
    text: str = Field(min_length=1, max_length=200)
    execute: bool = True
    confirm: bool = False
    confirmToken: str | None = Field(default=None, max_length=512)
    room: str | None = None


class EnvOverrideRequest(BaseModel):
    temperature: float | None = None
    humidity: float | None = None
    illuminance: float | None = None
    occupancy: bool | None = None
    outdoor_temp: float | None = None
    month: int | None = None


class EntityCommandRequest(BaseModel):
    service: str = Field(min_length=1, max_length=64)
    data: dict[str, Any] = Field(default_factory=dict)
    requestId: str | None = None


class ServiceCallRequest(BaseModel):
    target: dict[str, Any] = Field(default_factory=dict)
    data: dict[str, Any] = Field(default_factory=dict)
    requestId: str | None = Field(default=None, max_length=64)


class AutomationCreateRequest(BaseModel):
    key: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=64)
    description: str = ""
    enabled: bool = True
    mode: str = "single"
    trigger: dict[str, Any] = Field(default_factory=dict)
    conditions: list[dict[str, Any]] = Field(default_factory=list)
    actions: list[dict[str, Any]] = Field(default_factory=list)


class AutomationUpdateRequest(BaseModel):
    name: str | None = None
    description: str | None = None
    enabled: bool | None = None
    mode: str | None = None
    trigger: dict[str, Any] | None = None
    conditions: list[dict[str, Any]] | None = None
    actions: list[dict[str, Any]] | None = None


class DashboardLayoutRequest(BaseModel):
    data: dict[str, Any] = Field(default_factory=dict)


class BackupRestoreRequest(BaseModel):
    data: dict[str, Any] = Field(default_factory=dict)


class BackupSnapshotCreateRequest(BaseModel):
    label: str = Field(default="手动快照", min_length=1, max_length=128)


class ConversationCreateRequest(BaseModel):
    title: str = Field(default="新的对话", min_length=1, max_length=128)


class ConversationMessageRequest(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    room: str | None = Field(default=None, max_length=32)


class VacuumStartRequest(BaseModel):
    speed: float | None = Field(default=None, ge=50, le=800)


class VacuumRouteRequest(BaseModel):
    """导入路线图：支持 {name, points:[[x,y],...]} 或 GeoJSON LineString。"""

    name: str | None = Field(default=None, max_length=64)
    points: list[list[float]] | None = None
    type: str | None = None
    coordinates: list[list[float]] | None = None
