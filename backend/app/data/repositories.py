from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.data.models import (
    AppSetting,
    ApiToken,
    AuditLog,
    Automation,
    AutomationRule,
    AutomationRun,
    Command,
    Conversation,
    ConversationMessage,
    DashboardLayout,
    Device,
    DeviceOverride,
    DeviceStateLog,
    Entity,
    EntityStateLog,
    EnvSample,
    Floorplan,
    Furniture,
    FurnitureType,
    Home,
    Notification,
    Room,
    Scene,
    SceneRun,
    User,
    utcnow,
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_username(self, username: str) -> User | None:
        return await self.session.scalar(select(User).where(User.username == username))

    async def get(self, user_id: int) -> User | None:
        return await self.session.get(User, user_id)


class HomeRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def first(self) -> Home | None:
        return await self.session.scalar(select(Home).order_by(Home.id).limit(1))

    async def get(self, home_id: int) -> Home | None:
        return await self.session.get(Home, home_id)


class RoomRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_by_home(self, home_id: int) -> list[Room]:
        result = await self.session.scalars(
            select(Room).where(Room.home_id == home_id).order_by(Room.sort_order, Room.id)
        )
        return list(result)

    async def get_by_name(self, home_id: int, name: str) -> Room | None:
        return await self.session.scalar(
            select(Room).where(Room.home_id == home_id, Room.name == name)
        )


class FurnitureTypeRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_all(self) -> list[FurnitureType]:
        result = await self.session.scalars(
            select(FurnitureType).order_by(FurnitureType.category, FurnitureType.sort_order)
        )
        return list(result)

    async def get_by_key(self, key: str) -> FurnitureType | None:
        return await self.session.scalar(select(FurnitureType).where(FurnitureType.key == key))

    async def map_by_keys(self) -> dict[str, FurnitureType]:
        return {item.key: item for item in await self.list_all()}


class FloorplanRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_home(self, home_id: int) -> Floorplan | None:
        return await self.session.scalar(select(Floorplan).where(Floorplan.home_id == home_id))

    async def create(self, home_id: int, data: dict[str, Any] | None = None) -> Floorplan:
        floorplan = Floorplan(home_id=home_id, revision=0, data=data or {"version": 1, "objects": []})
        self.session.add(floorplan)
        await self.session.flush()
        return floorplan


class FurnitureRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list(
        self,
        home_id: int,
        *,
        room_id: int | None = None,
        category: str | None = None,
        keyword: str | None = None,
    ) -> list[Furniture]:
        stmt = select(Furniture).where(Furniture.home_id == home_id)
        if room_id is not None:
            stmt = stmt.where(Furniture.room_id == room_id)
        if keyword:
            like = f"%{keyword}%"
            stmt = stmt.where(or_(Furniture.name.ilike(like), Furniture.type_key.ilike(like)))
        stmt = stmt.order_by(Furniture.id)
        rows = list(await self.session.scalars(stmt))
        if category:
            types = await FurnitureTypeRepository(self.session).map_by_keys()
            rows = [row for row in rows if types.get(row.type_key) and types[row.type_key].category == category]
        return rows

    async def get_by_object(self, home_id: int, object_id: str) -> Furniture | None:
        return await self.session.scalar(
            select(Furniture).where(
                Furniture.home_id == home_id, Furniture.object_id == object_id
            )
        )

    async def upsert(
        self,
        home_id: int,
        object_id: str,
        payload: dict[str, Any],
    ) -> Furniture:
        item = await self.get_by_object(home_id, object_id)
        if item is None:
            item = Furniture(home_id=home_id, object_id=object_id)
            self.session.add(item)
        for key, value in payload.items():
            setattr(item, key, value)
        await self.session.flush()
        return item

    async def delete_missing(self, home_id: int, keep_object_ids: set[str]) -> list[str]:
        rows = list(
            await self.session.scalars(select(Furniture).where(Furniture.home_id == home_id))
        )
        removed: list[str] = []
        for row in rows:
            if row.object_id not in keep_object_ids:
                removed.append(row.object_id)
                await self.session.delete(row)
        await self.session.flush()
        return removed


class DeviceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_by_home(self, home_id: int) -> list[Device]:
        return list(
            await self.session.scalars(
                select(Device).where(Device.home_id == home_id).order_by(Device.id)
            )
        )

    async def get(self, device_id: int) -> Device | None:
        return await self.session.get(Device, device_id)

    async def get_by_object(self, home_id: int, object_id: str) -> Device | None:
        return await self.session.scalar(
            select(Device).where(Device.home_id == home_id, Device.object_id == object_id)
        )

    async def find(self, home_id: int, *, room_name: str | None, type_key: str | None) -> list[Device]:
        stmt = select(Device).where(Device.home_id == home_id)
        if type_key:
            stmt = stmt.where(Device.type_key == type_key)
        if room_name:
            room = await RoomRepository(self.session).get_by_name(home_id, room_name)
            if room is None:
                return []
            stmt = stmt.where(Device.room_id == room.id)
        return list(await self.session.scalars(stmt.order_by(Device.id)))

    async def delete_by_object_ids(self, home_id: int, object_ids: list[str]) -> None:
        if not object_ids:
            return
        await self.session.execute(
            delete(Device).where(Device.home_id == home_id, Device.object_id.in_(object_ids))
        )
        await self.session.flush()

    async def add_log(
        self,
        device_id: int,
        capability: str,
        value: Any,
        *,
        source: str = "device",
        request_id: str | None = None,
    ) -> None:
        self.session.add(
            DeviceStateLog(
                device_id=device_id,
                capability=capability,
                value=value,
                source=source,
                request_id=request_id,
            )
        )

    async def list_logs(self, device_id: int, limit: int = 100) -> list[DeviceStateLog]:
        return list(
            await self.session.scalars(
                select(DeviceStateLog)
                .where(DeviceStateLog.device_id == device_id)
                .order_by(DeviceStateLog.ts.desc())
                .limit(limit)
            )
        )

    async def history(self, device_id: int, capability: str, limit: int = 200) -> list[DeviceStateLog]:
        return list(
            await self.session.scalars(
                select(DeviceStateLog)
                .where(
                    DeviceStateLog.device_id == device_id,
                    DeviceStateLog.capability == capability,
                )
                .order_by(DeviceStateLog.ts.desc())
                .limit(limit)
            )
        )

    async def active_override(self, device_id: int) -> DeviceOverride | None:
        return await self.session.scalar(
            select(DeviceOverride).where(
                DeviceOverride.device_id == device_id, DeviceOverride.until > _now()
            )
        )

    async def set_override(self, device_id: int, *, ttl_s: int, by_user: str) -> DeviceOverride:
        existing = await self.session.scalar(
            select(DeviceOverride).where(DeviceOverride.device_id == device_id)
        )
        until = datetime.fromtimestamp(_now().timestamp() + ttl_s, tz=timezone.utc)
        if existing is None:
            existing = DeviceOverride(device_id=device_id, until=until, by_user=by_user)
            self.session.add(existing)
        else:
            existing.until = until
            existing.by_user = by_user
        await self.session.flush()
        return existing


class EntityRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, entity_id: str) -> Entity | None:
        return await self.session.scalar(select(Entity).where(Entity.entity_id == entity_id))

    async def get_by_pk(self, entity_pk: int) -> Entity | None:
        return await self.session.get(Entity, entity_pk)

    async def list_by_device(self, device_id: int) -> list[Entity]:
        return list(
            await self.session.scalars(
                select(Entity).where(Entity.device_id == device_id).order_by(Entity.id)
            )
        )

    async def list_by_home(
        self,
        home_id: int,
        *,
        domain: str | None = None,
        area_id: int | None = None,
        device_id: int | None = None,
        keyword: str | None = None,
    ) -> list[Entity]:
        stmt = select(Entity).join(Device, Entity.device_id == Device.id).where(Device.home_id == home_id)
        if domain:
            stmt = stmt.where(Entity.domain == domain)
        if area_id is not None:
            stmt = stmt.where(Device.room_id == area_id)
        if device_id is not None:
            stmt = stmt.where(Entity.device_id == device_id)
        if keyword:
            like = f"%{keyword}%"
            stmt = stmt.where(or_(Entity.entity_id.ilike(like), Entity.name.ilike(like)))
        return list(await self.session.scalars(stmt.order_by(Entity.domain, Entity.entity_id)))

    async def list_all(self) -> list[Entity]:
        return list(await self.session.scalars(select(Entity).order_by(Entity.domain, Entity.entity_id)))

    async def list_by_device_type(self, type_key: str) -> list[Entity]:
        return list(
            await self.session.scalars(
                select(Entity)
                .join(Device, Entity.device_id == Device.id)
                .where(Device.type_key == type_key)
                .order_by(Entity.entity_id)
            )
        )

    async def add_log(
        self,
        entity: Entity,
        *,
        source: str = "system",
    ) -> None:
        self.session.add(
            EntityStateLog(
                entity_pk=entity.id,
                entity_id=entity.entity_id,
                state=entity.state,
                attributes=entity.attributes or {},
                source=source,
            )
        )

    async def history(self, entity_id: str, limit: int = 200) -> list[EntityStateLog]:
        return list(
            await self.session.scalars(
                select(EntityStateLog)
                .where(EntityStateLog.entity_id == entity_id)
                .order_by(EntityStateLog.ts.desc())
                .limit(limit)
            )
        )

    async def history_since(
        self, entity_id: str, since: datetime, limit: int = 5000
    ) -> list[EntityStateLog]:
        return list(
            await self.session.scalars(
                select(EntityStateLog)
                .where(EntityStateLog.entity_id == entity_id, EntityStateLog.ts >= since)
                .order_by(EntityStateLog.ts.asc())
                .limit(limit)
            )
        )

    async def recent_logs_since(
        self, home_id: int, since: datetime, limit: int = 200
    ) -> list[tuple[EntityStateLog, Entity, Device]]:
        rows = await self.session.execute(
            select(EntityStateLog, Entity, Device)
            .join(Entity, EntityStateLog.entity_pk == Entity.id)
            .join(Device, Entity.device_id == Device.id)
            .where(Device.home_id == home_id, EntityStateLog.ts >= since)
            .order_by(EntityStateLog.ts.desc())
            .limit(limit)
        )
        return [(log, entity, device) for log, entity, device in rows]


class CommandRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
    async def create(
        self,
        *,
        device_id: int,
        request_id: str,
        capability: str,
        value: Any,
        issued_by: str,
        payload: dict[str, Any] | None = None,
    ) -> Command:
        command = Command(
            device_id=device_id,
            request_id=request_id,
            capability=capability,
            value=value,
            issued_by=issued_by,
            payload=payload or {},
            status="pending",
        )
        self.session.add(command)
        await self.session.flush()
        return command

    async def by_request_id(self, request_id: str) -> Command | None:
        return await self.session.scalar(select(Command).where(Command.request_id == request_id))

    async def recent(self, device_id: int, limit: int = 20) -> list[Command]:
        return list(
            await self.session.scalars(
                select(Command)
                .where(Command.device_id == device_id)
                .order_by(Command.created_at.desc())
                .limit(limit)
            )
        )


class SceneRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_by_home(self, home_id: int) -> list[Scene]:
        return list(
            await self.session.scalars(
                select(Scene).where(Scene.home_id == home_id).order_by(Scene.priority.desc(), Scene.id)
            )
        )

    async def get(self, scene_id: int) -> Scene | None:
        return await self.session.get(Scene, scene_id)

    async def create_run(self, scene_id: int, request_id: str) -> SceneRun:
        run = SceneRun(scene_id=scene_id, request_id=request_id, status="running", trace=[])
        self.session.add(run)
        await self.session.flush()
        return run

    async def get_run(self, run_id: int) -> SceneRun | None:
        return await self.session.get(SceneRun, run_id)

    async def recent_runs_since(self, home_id: int, since: datetime, limit: int = 100) -> list[tuple[SceneRun, Scene]]:
        rows = await self.session.execute(
            select(SceneRun, Scene)
            .join(Scene, SceneRun.scene_id == Scene.id)
            .where(Scene.home_id == home_id, SceneRun.started_at >= since)
            .order_by(SceneRun.started_at.desc())
            .limit(limit)
        )
        return [(run, scene) for run, scene in rows]


class EnvRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def latest(self, home_id: int, room_id: int | None = None) -> EnvSample | None:
        stmt = select(EnvSample).where(EnvSample.home_id == home_id)
        if room_id is not None:
            stmt = stmt.where(EnvSample.room_id == room_id)
        return await self.session.scalar(stmt.order_by(EnvSample.ts.desc()).limit(1))

    async def latest_per_room(self, home_id: int) -> list[EnvSample]:
        rooms = await RoomRepository(self.session).list_by_home(home_id)
        samples: list[EnvSample] = []
        for room in rooms:
            sample = await self.latest(home_id, room.id)
            if sample:
                samples.append(sample)
        return samples

    async def history(self, home_id: int, room_id: int | None = None, limit: int = 100) -> list[EnvSample]:
        stmt = select(EnvSample).where(EnvSample.home_id == home_id)
        if room_id is not None:
            stmt = stmt.where(EnvSample.room_id == room_id)
        return list(
            await self.session.scalars(stmt.order_by(EnvSample.ts.desc()).limit(limit))
        )


class SettingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, key: str, default: Any = None) -> Any:
        row = await self.session.get(AppSetting, key)
        return row.value if row else default

    async def all(self) -> dict[str, Any]:
        rows = list(await self.session.scalars(select(AppSetting)))
        return {row.key: row.value for row in rows}

    async def set(self, key: str, value: Any) -> None:
        row = await self.session.get(AppSetting, key)
        if row is None:
            self.session.add(AppSetting(key=key, value=value))
        else:
            row.value = value
        await self.session.flush()

    async def delete(self, key: str) -> None:
        row = await self.session.get(AppSetting, key)
        if row is not None:
            await self.session.delete(row)
            await self.session.flush()


class AutomationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_enabled(self, home_id: int) -> list[AutomationRule]:
        return list(
            await self.session.scalars(
                select(AutomationRule)
                .where(AutomationRule.home_id == home_id, AutomationRule.enabled.is_(True))
                .order_by(AutomationRule.priority.desc())
            )
        )

    async def list_all(self, home_id: int) -> list[AutomationRule]:
        return list(
            await self.session.scalars(
                select(AutomationRule)
                .where(AutomationRule.home_id == home_id)
                .order_by(AutomationRule.priority.desc())
            )
        )

    async def get(self, rule_id: int) -> AutomationRule | None:
        return await self.session.get(AutomationRule, rule_id)


class AutomationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_by_home(self, home_id: int) -> list[Automation]:
        return list(
            await self.session.scalars(
                select(Automation)
                .where(Automation.home_id == home_id)
                .order_by(Automation.id)
            )
        )

    async def list_enabled(self, home_id: int) -> list[Automation]:
        return [
            item
            for item in await self.list_by_home(home_id)
            if item.enabled
        ]

    async def get(self, automation_id: int) -> Automation | None:
        return await self.session.get(Automation, automation_id)

    async def create_run(self, automation: Automation, trigger: dict[str, Any] | None = None) -> AutomationRun:
        run = AutomationRun(
            automation_id=automation.id,
            trigger=trigger or automation.trigger or {},
            status="running",
            trace=[],
        )
        self.session.add(run)
        automation.last_triggered = utcnow()
        await self.session.flush()
        return run

    async def get_run(self, run_id: int) -> AutomationRun | None:
        return await self.session.get(AutomationRun, run_id)

    async def recent_runs(self, automation_id: int, limit: int = 20) -> list[AutomationRun]:
        return list(
            await self.session.scalars(
                select(AutomationRun)
                .where(AutomationRun.automation_id == automation_id)
                .order_by(AutomationRun.started_at.desc())
                .limit(limit)
            )
        )

    async def recent_runs_since(
        self, home_id: int, since: datetime, limit: int = 100
    ) -> list[tuple[AutomationRun, Automation]]:
        rows = await self.session.execute(
            select(AutomationRun, Automation)
            .join(Automation, AutomationRun.automation_id == Automation.id)
            .where(Automation.home_id == home_id, AutomationRun.started_at >= since)
            .order_by(AutomationRun.started_at.desc())
            .limit(limit)
        )
        return [(run, automation) for run, automation in rows]


class DashboardLayoutRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, home_id: int) -> DashboardLayout | None:
        return await self.session.scalar(
            select(DashboardLayout).where(DashboardLayout.home_id == home_id)
        )

    async def save(self, home_id: int, data: dict[str, Any]) -> DashboardLayout:
        layout = await self.get(home_id)
        if layout is None:
            layout = DashboardLayout(home_id=home_id, data=data)
            self.session.add(layout)
        else:
            layout.data = data
        await self.session.flush()
        return layout


class NotificationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_by_home(
        self, home_id: int, limit: int = 50, unread_only: bool = False
    ) -> list[Notification]:
        statement = select(Notification).where(Notification.home_id == home_id)
        if unread_only:
            statement = statement.where(Notification.read_at.is_(None))
        return list(
            await self.session.scalars(
                statement.order_by(Notification.created_at.desc()).limit(limit)
            )
        )

    async def get(self, notification_id: int) -> Notification | None:
        return await self.session.get(Notification, notification_id)

    async def unread_count(self, home_id: int) -> int:
        return int(
            await self.session.scalar(
                select(func.count())
                .select_from(Notification)
                .where(Notification.home_id == home_id, Notification.read_at.is_(None))
            )
            or 0
        )

    async def mark_read(self, notification: Notification) -> Notification:
        if notification.read_at is None:
            notification.read_at = utcnow()
            await self.session.commit()
        return notification

    async def mark_all_read(self, home_id: int) -> int:
        rows = await self.list_by_home(home_id, limit=10_000, unread_only=True)
        now = utcnow()
        for row in rows:
            row.read_at = now
        if rows:
            await self.session.commit()
        return len(rows)

    async def add(
        self,
        home_id: int,
        title: str,
        message: str,
        source: str = "automation",
    ) -> Notification:
        notification = Notification(
            home_id=home_id,
            title=title[:128] or "通知",
            message=message,
            source=source,
        )
        self.session.add(notification)
        await self.session.flush()
        return notification


class ApiTokenRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_hash(self, token_hash: str) -> ApiToken | None:
        return await self.session.scalar(
            select(ApiToken).where(ApiToken.token_hash == token_hash)
        )

    async def get_for_user(self, token_id: int, user_id: int) -> ApiToken | None:
        return await self.session.scalar(
            select(ApiToken).where(ApiToken.id == token_id, ApiToken.user_id == user_id)
        )

    async def list_by_user(self, user_id: int) -> list[ApiToken]:
        return list(
            await self.session.scalars(
                select(ApiToken)
                .where(ApiToken.user_id == user_id)
                .order_by(ApiToken.created_at.desc(), ApiToken.id.desc())
            )
        )

    async def add(self, token: ApiToken) -> ApiToken:
        self.session.add(token)
        await self.session.flush()
        return token


class AuditRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, actor: str, action: str, target: str = "", detail: dict[str, Any] | None = None) -> None:
        self.session.add(AuditLog(actor=actor, action=action, target=target, detail=detail or {}))

    async def list_logs(
        self,
        limit: int = 50,
        offset: int = 0,
        actor: str | None = None,
        action: str | None = None,
        target: str | None = None,
        since: datetime | None = None,
        until: datetime | None = None,
    ) -> tuple[list[AuditLog], int]:
        conditions = []
        if actor:
            conditions.append(AuditLog.actor.ilike(f"%{actor}%"))
        if action:
            conditions.append(AuditLog.action == action)
        if target:
            conditions.append(AuditLog.target.ilike(f"%{target}%"))
        if since is not None:
            conditions.append(AuditLog.ts >= since)
        if until is not None:
            conditions.append(AuditLog.ts <= until)

        base = select(AuditLog)
        count_stmt = select(func.count()).select_from(AuditLog)
        if conditions:
            base = base.where(*conditions)
            count_stmt = count_stmt.where(*conditions)

        total = int(await self.session.scalar(count_stmt) or 0)
        rows = await self.session.scalars(
            base.order_by(AuditLog.ts.desc(), AuditLog.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(rows), total

    async def list_actions(self) -> list[str]:
        rows = await self.session.scalars(
            select(AuditLog.action).distinct().order_by(AuditLog.action)
        )
        return [str(item) for item in rows if item]


class ConversationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self, *, home_id: int, user_id: int | None, title: str
    ) -> Conversation:
        conversation = Conversation(home_id=home_id, user_id=user_id, title=title, context={})
        self.session.add(conversation)
        await self.session.flush()
        return conversation

    async def list_by_home_user(
        self, home_id: int, user_id: int | None, limit: int = 50
    ) -> list[Conversation]:
        return list(
            await self.session.scalars(
                select(Conversation)
                .where(Conversation.home_id == home_id, Conversation.user_id == user_id)
                .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
                .limit(limit)
            )
        )

    async def get(self, conversation_id: int) -> Conversation | None:
        return await self.session.get(Conversation, conversation_id)

    async def list_messages(
        self, conversation_id: int, limit: int = 200
    ) -> list[ConversationMessage]:
        return list(
            await self.session.scalars(
                select(ConversationMessage)
                .where(ConversationMessage.conversation_id == conversation_id)
                .order_by(ConversationMessage.created_at.asc(), ConversationMessage.id.asc())
                .limit(limit)
            )
        )

    async def add_message(
        self,
        conversation_id: int,
        *,
        role: str,
        text: str,
        payload: dict[str, Any] | None = None,
    ) -> ConversationMessage:
        message = ConversationMessage(
            conversation_id=conversation_id,
            role=role,
            text=text,
            payload=payload or {},
        )
        self.session.add(message)
        await self.session.flush()
        return message


async def count_rows(session: AsyncSession, model: Any) -> int:
    return int(await session.scalar(select(func.count()).select_from(model)) or 0)
