import asyncio
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import assist, auth, audit, automation, automation_v2, backup, catalog, config, dashboard, devices, entities, env, floorplan, furniture, health, integrations, logbook, nl, notifications, scenes, services, speech, states, vacuum, webhook, ws
from app.core.config import settings
from app.core.errors import DomainError
from app.data.availability import device_availability_loop
from app.data.backup import snapshot_loop
from app.data.db import dispose_db, init_db
from app.device.simulator import simulator_loop
from app.device.vacuum_service import vacuum_loop
from app.device.mqtt_bridge import mqtt_bridge
from app.strategy.automation_service import automation_loop
from app.strategy.automation_engine import automation_engine_loop
from app.data.maintenance import history_cleanup_loop


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    await init_db()

    tasks: list[asyncio.Task[None]] = []
    if settings.simulator_enabled:
        tasks.append(asyncio.create_task(simulator_loop()))
    if settings.vacuum_enabled:
        tasks.append(asyncio.create_task(vacuum_loop()))
    if settings.automation_enabled:
        tasks.append(asyncio.create_task(automation_loop()))
    if settings.automation_engine_enabled:
        tasks.append(asyncio.create_task(automation_engine_loop()))
    if settings.history_cleanup_enabled:
        tasks.append(asyncio.create_task(history_cleanup_loop()))
    if settings.device_availability_enabled:
        tasks.append(asyncio.create_task(device_availability_loop()))
    if settings.backup_snapshot_enabled:
        tasks.append(asyncio.create_task(snapshot_loop()))

    mqtt_bridge.start(asyncio.get_running_loop())
    if settings.mqtt_enabled:
        tasks.append(asyncio.create_task(mqtt_bridge.heartbeat_loop()))

    try:
        yield
    finally:
        mqtt_bridge.stop()
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await dispose_db()


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(DomainError)
async def domain_error_handler(_, exc: DomainError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.message, "code": exc.code},
    )


@app.get("/", include_in_schema=False)
async def root() -> dict[str, str]:
    return {"name": settings.app_name, "docs": "/docs", "api": settings.api_prefix}


app.include_router(health.router, prefix=settings.api_prefix)
app.include_router(assist.router, prefix=settings.api_prefix)
app.include_router(speech.router, prefix=settings.api_prefix)
app.include_router(auth.router, prefix=settings.api_prefix)
app.include_router(catalog.router, prefix=settings.api_prefix)
app.include_router(config.router, prefix=settings.api_prefix)
app.include_router(dashboard.router, prefix=settings.api_prefix)
app.include_router(floorplan.router, prefix=settings.api_prefix)
app.include_router(furniture.router, prefix=settings.api_prefix)
app.include_router(devices.router, prefix=settings.api_prefix)
app.include_router(entities.router, prefix=settings.api_prefix)
app.include_router(services.router, prefix=settings.api_prefix)
app.include_router(states.router, prefix=settings.api_prefix)
app.include_router(integrations.router, prefix=settings.api_prefix)
app.include_router(logbook.router, prefix=settings.api_prefix)
app.include_router(scenes.router, prefix=settings.api_prefix)
app.include_router(vacuum.router, prefix=settings.api_prefix)
app.include_router(env.router, prefix=settings.api_prefix)
app.include_router(automation.router, prefix=settings.api_prefix)
app.include_router(automation_v2.router, prefix=settings.api_prefix)
app.include_router(audit.router, prefix=settings.api_prefix)
app.include_router(backup.router, prefix=settings.api_prefix)
app.include_router(notifications.router, prefix=settings.api_prefix)
app.include_router(nl.router, prefix=settings.api_prefix)
app.include_router(webhook.router, prefix=settings.api_prefix)
app.include_router(ws.router)
