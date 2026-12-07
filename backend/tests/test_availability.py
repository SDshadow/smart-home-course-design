import asyncio
from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.data.availability import (
    expire_stale_devices,
    is_stale,
    parse_availability,
    set_device_availability,
)
from app.data.models import Base, Device, Entity, Home, utcnow
from app.data.repositories import DeviceRepository, EntityRepository


def test_parse_availability_payloads():
    assert parse_availability("online") is True
    assert parse_availability("OFFLINE") is False
    assert parse_availability("on", "on", "off") is True
    assert parse_availability("off", "on", "off") is False
    assert parse_availability("up") is True
    assert parse_availability("garbage") is None
    assert parse_availability("") is None


def test_is_stale_handles_naive_and_aware_timestamps():
    now = datetime(2026, 12, 7, 12, 0, 0, tzinfo=timezone.utc)
    assert is_stale(now - timedelta(seconds=200), 120, now) is True
    assert is_stale(now - timedelta(seconds=30), 120, now) is False
    assert is_stale(None, 120, now) is True

    naive = (now - timedelta(seconds=200)).replace(tzinfo=None)
    assert is_stale(naive, 120, now) is True


def _entity(device: Device, entity_id: str) -> Entity:
    return Entity(
        device_id=device.id,
        entity_id=entity_id,
        unique_id=f"unique_{entity_id}",
        name=entity_id,
        domain=entity_id.split(".")[0],
        key="main",
        state="on",
        attributes={},
        available=True,
    )


def test_expire_only_external_devices_and_restore(tmp_path):
    url = f"sqlite+aiosqlite:///{tmp_path / 'availability.db'}"

    async def run() -> None:
        engine = create_async_engine(url)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        Session = async_sessionmaker(engine, expire_on_commit=False)

        async with Session() as session:
            session.add(Home(name="测试家庭"))
            await session.flush()
            stale = utcnow() - timedelta(minutes=10)
            external = Device(
                home_id=1,
                object_id="ext_sensor_1",
                type_key="external",
                name="外部传感器",
                online=True,
                state={},
                reported_at=stale,
            )
            simulated = Device(
                home_id=1,
                object_id="light-1",
                type_key="light",
                name="演示灯",
                online=True,
                state={},
                reported_at=stale,
            )
            session.add_all([external, simulated])
            await session.flush()
            external_entity = _entity(external, "sensor.ext_sensor_1_temp")
            simulated_entity = _entity(simulated, "light.light_1")
            session.add_all([external_entity, simulated_entity])
            await session.commit()
            external_id = external.id
            simulated_id = simulated.id

        async with Session() as session:
            expired = await expire_stale_devices(session, 120)
            await session.commit()
            assert [device.id for device, _ in expired] == [external_id]

            external = await DeviceRepository(session).get(external_id)
            simulated = await DeviceRepository(session).get(simulated_id)
            assert external is not None and external.online is False
            assert simulated is not None and simulated.online is True
            external_entity = await EntityRepository(session).get("sensor.ext_sensor_1_temp")
            simulated_entity = await EntityRepository(session).get("light.light_1")
            assert external_entity is not None and external_entity.available is False
            assert simulated_entity is not None and simulated_entity.available is True

            await set_device_availability(session, external, True)
            await session.commit()
            assert external.online is True
            assert external_entity.available is True
            assert external.reported_at >= utcnow() - timedelta(seconds=5)

        await engine.dispose()

    asyncio.run(run())
