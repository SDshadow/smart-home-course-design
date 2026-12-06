from typing import Any, Protocol

from app.data.models import Device


class DeviceAdapter(Protocol):
    """Transport-facing device abstraction.

    Swapping the simulator for MQTT/HTTP hardware only requires another
    implementation of this protocol.
    """

    async def execute(self, device: Device, capability: str, value: Any) -> dict[str, Any]:
        """Apply a command and return the new device state."""
        ...
