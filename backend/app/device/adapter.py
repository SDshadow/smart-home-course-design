import asyncio
import copy
import random
from typing import Any

from app.core.config import settings
from app.core.errors import CommandTimeoutError, DeviceOfflineError, DomainError
from app.data.models import Device, utcnow
from app.device.base import DeviceAdapter


class SimulatedDeviceAdapter(DeviceAdapter):
    """In-process device simulator.

    Adds realistic latency, occasional failures and state transitions so the
    command chain (retry / timeout / feedback) can be demonstrated without
    physical hardware.
    """

    def __init__(
        self,
        *,
        failure_rate: float | None = None,
        min_latency: float = 0.05,
        max_latency: float = 0.2,
    ) -> None:
        self.failure_rate = (
            settings.simulator_failure_rate if failure_rate is None else failure_rate
        )
        self.min_latency = min_latency
        self.max_latency = max_latency

    async def execute(self, device: Device, capability: str, value: Any) -> dict[str, Any]:
        if not device.online:
            raise DeviceOfflineError(f"设备「{device.name}」离线，无法执行")

        await asyncio.sleep(random.uniform(self.min_latency, self.max_latency))

        if random.random() < self.failure_rate:
            raise CommandTimeoutError("设备未在超时时间内响应（模拟故障）")

        state = copy.deepcopy(device.state or {})
        state[capability] = value

        # A few device-specific side effects keep the simulation believable.
        if capability == "power":
            state["status"] = "on" if value else "off"
            if device.type_key == "ac" and value and "current_temp" not in state:
                state["current_temp"] = 29.0
        if device.type_key == "ac" and capability == "target_temp":
            state["power"] = True
            state["status"] = "cooling"
        if device.type_key == "light" and capability == "power" and value:
            state.setdefault("brightness", 80)
        if device.type_key == "curtain" and capability == "opening":
            state["power"] = value > 0

        device.state = state
        device.reported_at = utcnow()
        return state


class CommandFailure(DomainError):
    status_code = 502

    def __init__(self, message: str = "设备执行失败") -> None:
        super().__init__(message, code="command_failed")
