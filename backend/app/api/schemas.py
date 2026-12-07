from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    id: int
    username: str
    display_name: str
    role: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class FloorplanSaveRequest(BaseModel):
    revision: int = Field(ge=0)
    data: dict[str, Any]


class ObjectPatchRequest(BaseModel):
    updates: dict[str, Any]


class CommandRequest(BaseModel):
    capability: str = Field(min_length=1, max_length=32)
    value: Any
    requestId: str | None = Field(default=None, max_length=64)


class SceneActionTarget(BaseModel):
    model_config = ConfigDict(extra="allow")

    room: str | None = Field(default=None, max_length=32)
    type: str | None = Field(default=None, max_length=32)
    deviceId: int | None = Field(default=None, ge=1)


class SceneAction(BaseModel):
    model_config = ConfigDict(extra="allow")

    target: SceneActionTarget = Field(default_factory=SceneActionTarget)
    capability: str = Field(min_length=1, max_length=32)
    value: Any = None
    delay_ms: int = Field(default=0, ge=0, le=60_000)


class SceneCreateRequest(BaseModel):
    key: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=64)
    icon: str = "sparkles"
    description: str = ""
    priority: int = 50
    cooldown_s: int = 0
    actions: list[SceneAction] = Field(default_factory=list)
    condition: dict[str, Any] = Field(default_factory=dict)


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
    room: str | None = None
    context: dict[str, Any] | None = None


class EnvOverrideRequest(BaseModel):
    temperature: float | None = Field(default=None, ge=-30, le=60)
    humidity: float | None = Field(default=None, ge=0, le=100)
    illuminance: float | None = Field(default=None, ge=0, le=100_000)
    occupancy: bool | None = None
    outdoor_temp: float | None = Field(default=None, ge=-50, le=60)
    month: int | None = Field(default=None, ge=1, le=12)
