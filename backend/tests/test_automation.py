"""E1：自动策略的冲突分组与「连续无人时长」计算。"""

import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from app.strategy.automation_service import AutomationService, _intent_group


def test_intent_group_merges_same_room_devices():
    assert _intent_group({"type_key": "ac"}, "power") == "hvac"
    assert _intent_group({"type_key": "ac"}, "target_temp") == "hvac"
    assert _intent_group({"type_key": "light"}, "power") == "lighting"
    assert _intent_group({"type_key": "light"}, "brightness") == "lighting"
    assert _intent_group({"type_key": "curtain"}, "opening") == "shade"
    assert _intent_group({"type_key": "dehumidifier"}, "target_humidity") == "humidity"
    assert _intent_group({"type_key": "socket"}, "power") == "socket"


def test_empty_for_counts_continuous_absence():
    now = datetime.now(timezone.utc)

    class FakeEnv:
        async def history(self, home_id, room_id, limit=100):
            return [
                SimpleNamespace(occupancy=False, ts=now - timedelta(seconds=3)),
                SimpleNamespace(occupancy=False, ts=now - timedelta(seconds=6)),
                SimpleNamespace(occupancy=False, ts=now - timedelta(seconds=9)),
                SimpleNamespace(occupancy=True, ts=now - timedelta(seconds=12)),
            ]

    service = AutomationService.__new__(AutomationService)
    service.env = FakeEnv()
    seconds = asyncio.run(service._empty_for_s(home_id=1, room_id=2))
    assert 9 <= seconds <= 12


def test_empty_for_is_zero_when_someone_is_home():
    now = datetime.now(timezone.utc)

    class FakeEnv:
        async def history(self, home_id, room_id, limit=100):
            return [SimpleNamespace(occupancy=True, ts=now)]

    service = AutomationService.__new__(AutomationService)
    service.env = FakeEnv()
    assert asyncio.run(service._empty_for_s(home_id=1, room_id=2)) == 0.0
