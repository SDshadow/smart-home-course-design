"""HA-style automation engine: trigger -> conditions -> actions with trace."""

import asyncio
import fnmatch
import logging
from datetime import date, datetime, time as dtime, timezone
from typing import Any

from app.control.entities import EntityService
from app.core.config import settings
from app.core.ws import manager
from app.data.db import SessionLocal
from app.data.models import Automation, utcnow
from app.data.repositories import (
    AutomationRepository,
    EntityRepository,
    HomeRepository,
    NotificationRepository,
)
from app.device.mqtt_bridge import mqtt_bridge
from app.strategy.sun import event_time as sun_event_time
from app.strategy.sun import sun_times
from app.strategy.templates import render_template

_task_refs: set[asyncio.Task[Any]] = set()
logger = logging.getLogger(__name__)

MAX_AUTOMATION_RETRIES = 10


def retry_policy() -> dict[str, Any]:
    """Return the effective retry policy exposed to the API and engine."""

    enabled = bool(settings.automation_retry_enabled)
    max_retries = 0
    if enabled:
        max_retries = max(0, min(int(settings.automation_max_retries), MAX_AUTOMATION_RETRIES))
    return {
        "enabled": enabled,
        "maxRetries": max_retries,
        "delaySeconds": max(0.0, float(settings.automation_retry_delay_s)),
    }


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _entity_state(states: dict[str, Any], entity_id: str) -> str | None:
    entity = states.get(entity_id)
    return entity.state if entity is not None else None


def _to_number(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _parse_time(value: str | None) -> dtime | None:
    if not value:
        return None
    try:
        parts = [int(part) for part in value.split(":")]
        while len(parts) < 3:
            parts.append(0)
        return dtime(parts[0], parts[1], parts[2])
    except (ValueError, TypeError):
        return None


def evaluate_condition(condition: dict[str, Any], states: dict[str, Any], now: datetime) -> bool:
    if not condition:
        return True
    kind = condition.get("condition")
    if kind == "and":
        return all(evaluate_condition(item, states, now) for item in condition.get("conditions", []))
    if kind == "or":
        return any(evaluate_condition(item, states, now) for item in condition.get("conditions", []))
    if kind == "not":
        nested = condition.get("conditions") or condition.get("condition")
        return not evaluate_condition(nested if isinstance(nested, dict) else {}, states, now)
    if kind == "state":
        entity_id = condition.get("entity_id")
        expected = condition.get("state", condition.get("to"))
        current = _entity_state(states, entity_id)
        if current is None:
            return False
        return current in {str(item) for item in _as_list(expected)}
    if kind == "numeric_state":
        current = _to_number(_entity_state(states, condition.get("entity_id")))
        if current is None:
            return False
        above = condition.get("above")
        below = condition.get("below")
        if above is not None and current <= float(above):
            return False
        if below is not None and current >= float(below):
            return False
        return True
    if kind == "time":
        after = _parse_time(condition.get("after"))
        before = _parse_time(condition.get("before"))
        current = now.time()
        if after and current < after:
            return False
        if before and current > before:
            return False
        return True
    if kind == "template":
        expression = condition.get("value") or condition.get("template")
        if not isinstance(expression, str) or not expression.strip():
            return False
        result = render_template(expression, {"states": states})
        if isinstance(result, bool):
            return result
        if isinstance(result, (int, float)):
            return bool(result)
        return str(result).strip().lower() in {"true", "on", "yes", "1"}
    return False


class AutomationEngine:
    def __init__(self) -> None:
        self._last_states: dict[str, str] = {}
        self._last_numeric: dict[str, float | None] = {}
        self._since: dict[tuple[int, str], datetime] = {}
        self._fired: set[tuple[int, str, str]] = set()
        self._time_fired: set[tuple[int, str]] = set()
        self._sun_fired: set[tuple[int, str, str]] = set()
        self._running: set[int] = set()
        self.last_tick: str | None = None
        self.last_error = ""

    def _holds(self, trigger: dict[str, Any], states: dict[str, Any]) -> bool:
        platform = trigger.get("platform")
        if platform == "state":
            current = _entity_state(states, trigger.get("entity_id"))
            expected = {str(item) for item in _as_list(trigger.get("to"))}
            return current is not None and current in expected
        if platform == "numeric_state":
            current = _to_number(_entity_state(states, trigger.get("entity_id")))
            if current is None:
                return False
            above = trigger.get("above")
            below = trigger.get("below")
            if above is not None and current <= float(above):
                return False
            if below is not None and current >= float(below):
                return False
            return True
        return False

    def evaluate_trigger(
        self,
        automation: Automation,
        states: dict[str, Any],
        now: datetime,
        events: list[dict[str, Any]] | None = None,
    ) -> bool:
        trigger = automation.trigger or {}
        platform = trigger.get("platform")
        key = str(trigger.get("entity_id") or trigger.get("topic") or platform)

        if platform == "mqtt":
            topic_pattern = trigger.get("topic")
            payload_pattern = trigger.get("payload")
            for event in events or []:
                topic = event.get("topic", "")
                payload = event.get("payload", "")
                topic_match = not topic_pattern or fnmatch.fnmatch(topic, topic_pattern)
                payload_match = payload_pattern is None or str(payload) == str(payload_pattern)
                if topic_match and payload_match:
                    return True
            return False

        if platform == "time":
            at = _parse_time(trigger.get("at"))
            if at is None:
                return False
            if (now.hour, now.minute) != (at.hour, at.minute):
                return False
            marker = (automation.id, now.strftime("%Y-%m-%d"))
            if marker in self._time_fired:
                return False
            self._time_fired.add(marker)
            return True

        if platform == "sun":
            event = str(trigger.get("event") or "sunrise")
            moment = sun_event_time(
                now.date(),
                event,
                settings.sun_latitude,
                settings.sun_longitude,
                offset=trigger.get("offset"),
                tz_offset_hours=settings.sun_timezone_offset,
            )
            if moment is None:
                return False
            delta = (now - moment).total_seconds()
            if delta < 0 or delta > 120:
                return False
            marker = (automation.id, event, now.date().isoformat())
            if marker in self._sun_fired:
                return False
            self._sun_fired.add(marker)
            return True

        if platform not in {"state", "numeric_state"}:
            return False

        holds = self._holds(trigger, states)
        since_key = (automation.id, key)
        for_seconds = trigger.get("for")
        fired_key = (automation.id, key, now.strftime("%Y-%m-%d"))

        if for_seconds:
            if not holds:
                self._since.pop(since_key, None)
                self._fired.discard(fired_key)
                return False
            since = self._since.setdefault(since_key, now)
            if (now - since).total_seconds() < float(for_seconds):
                return False
            if fired_key in self._fired:
                return False
            self._fired.add(fired_key)
            return True

        if platform == "state":
            current = _entity_state(states, trigger.get("entity_id"))
            previous = self._last_states.get(trigger.get("entity_id"))
            expected_from = trigger.get("from")
            if not holds or previous == current:
                return False
            if expected_from is not None and previous not in {str(item) for item in _as_list(expected_from)}:
                return False
            return True

        # numeric_state without for: trigger on crossing into range
        current_number = _to_number(_entity_state(states, trigger.get("entity_id")))
        previous_number = self._last_numeric.get(trigger.get("entity_id"))
        if not holds:
            return False
        if previous_number is None:
            return True
        above = trigger.get("above")
        below = trigger.get("below")
        previous_holds = True
        if above is not None and previous_number <= float(above):
            previous_holds = False
        if below is not None and previous_number >= float(below):
            previous_holds = False
        return not previous_holds

    def remember(self, states: dict[str, Any]) -> None:
        for entity_id, entity in states.items():
            self._last_states[entity_id] = entity.state
            self._last_numeric[entity_id] = _to_number(entity.state)

    async def tick(self) -> None:
        try:
            await self._tick_once()
            self.last_tick = datetime.now().isoformat()
            self.last_error = ""
        except Exception as exc:  # noqa: BLE001
            self.last_error = str(exc)
            logger.exception("automation tick failed")

    async def _tick_once(self) -> None:
        async with SessionLocal() as session:
            home = await HomeRepository(session).first()
            if home is None:
                return
            automations = await AutomationRepository(session).list_enabled(home.id)
            entities = await EntityRepository(session).list_by_home(home.id)
            states = {entity.entity_id: entity for entity in entities}
            events = mqtt_bridge.drain_events()
            now = datetime.now()

            for automation in automations:
                if automation.id in self._running:
                    continue
                try:
                    if not self.evaluate_trigger(automation, states, now, events):
                        continue
                    if not all(
                        evaluate_condition(condition, states, now)
                        for condition in (automation.conditions or [])
                    ):
                        continue
                except Exception:
                    continue
                await self.start_run(automation.id, trigger=automation.trigger, actor="automation")

            self.remember(states)

    async def trigger_webhook(
        self, webhook_id: str, payload: dict[str, Any] | None = None
    ) -> list[int]:
        """Fire enabled automations whose webhook trigger id matches."""

        async with SessionLocal() as session:
            home = await HomeRepository(session).first()
            if home is None:
                return []
            automations = await AutomationRepository(session).list_enabled(home.id)
            entities = await EntityRepository(session).list_by_home(home.id)
            states = {entity.entity_id: entity for entity in entities}
            now = datetime.now()

        matched: list[int] = []
        for automation in automations:
            trigger = automation.trigger or {}
            if trigger.get("platform") != "webhook":
                continue
            if str(trigger.get("webhook_id")) != str(webhook_id):
                continue
            try:
                if not all(
                    evaluate_condition(condition, states, now)
                    for condition in (automation.conditions or [])
                ):
                    continue
            except Exception:
                continue
            event = {
                "platform": "webhook",
                "webhook_id": str(webhook_id),
                "payload": payload or {},
                "received_at": now.isoformat(),
            }
            run_id = await self.start_run(automation.id, trigger=event, actor="webhook")
            if run_id is not None:
                matched.append(run_id)
        return matched

    async def start_run(
        self, automation_id: int, *, trigger: dict[str, Any] | None = None, actor: str = "automation"
    ) -> int | None:
        async with SessionLocal() as session:
            repo = AutomationRepository(session)
            automation = await repo.get(automation_id)
            if automation is None or not automation.enabled:
                return None
            if automation.id in self._running:
                return None
            run = await repo.create_run(automation, trigger=trigger)
            await session.commit()
            run_id = run.id
            self._running.add(automation.id)

        task = asyncio.create_task(self._execute(run_id, automation_id, actor))
        _task_refs.add(task)
        task.add_done_callback(_task_refs.discard)
        return run_id

    async def _run_actions(
        self,
        session: Any,
        actions: list[dict[str, Any]],
        states: dict[str, Any],
        trace: list[dict[str, Any]],
        actor: str,
        home_id: int | None = None,
        context: dict[str, Any] | None = None,
    ) -> bool:
        ok = True
        context = context or {}
        entity_service = EntityService(session)

        for action in actions:
            if "variables" in action:
                rendered: dict[str, Any] = {}
                variables = action.get("variables")
                for key, item in (variables if isinstance(variables, dict) else {}).items():
                    rendered[key] = render_template(item, context)
                    context[key] = rendered[key]
                trace.append(
                    {
                        "step": len(trace) + 1,
                        "action": "variables",
                        "keys": list(rendered),
                        "status": "ok",
                    }
                )
                continue

            if "delay" in action:
                seconds = action["delay"]
                if isinstance(seconds, dict):
                    seconds = seconds.get("seconds", 0)
                seconds = render_template(seconds, context)
                await asyncio.sleep(float(seconds))
                trace.append(
                    {
                        "step": len(trace) + 1,
                        "action": "delay",
                        "seconds": seconds,
                        "status": "ok",
                    }
                )
                continue

            if "choose" in action:
                options = action.get("choose") or []
                chosen = None
                for option in options:
                    conditions = option.get("conditions") or (
                        [option["condition"]] if option.get("condition") else []
                    )
                    if all(
                        evaluate_condition(condition, states, datetime.now())
                        for condition in conditions
                    ):
                        chosen = option
                        break
                trace.append(
                    {
                        "step": len(trace) + 1,
                        "action": "choose",
                        "status": "ok" if chosen else "skipped",
                        "message": "条件分支" if chosen else "没有条件分支命中",
                    }
                )
                if chosen:
                    ok = await self._run_actions(
                        session,
                        chosen.get("sequence") or [],
                        states,
                        trace,
                        actor,
                        home_id,
                        context,
                    ) and ok
                continue

            if "repeat" in action:
                spec = action.get("repeat") or {}
                count = int(spec.get("count", 1)) if isinstance(spec, dict) else int(spec)
                count = max(0, min(count, 50))
                trace.append(
                    {
                        "step": len(trace) + 1,
                        "action": "repeat",
                        "count": count,
                        "status": "ok",
                    }
                )
                for _ in range(count):
                    ok = await self._run_actions(
                        session,
                        spec.get("sequence", []) if isinstance(spec, dict) else [],
                        states,
                        trace,
                        actor,
                        home_id,
                        context,
                    ) and ok
                continue

            if "notification" in action:
                message = action.get("notification")
                if isinstance(message, dict):
                    message = message.get("message", "")
                message = render_template(str(message), context)
                title = render_template(str(action.get("title", "自动化通知")), context)
                notification_id = None
                if home_id is not None:
                    notification = await NotificationRepository(session).add(
                        home_id, str(title), str(message), source="automation"
                    )
                    await session.commit()
                    notification_id = notification.id
                await manager.broadcast(
                    {
                        "type": "notification",
                        "id": notification_id,
                        "title": title,
                        "message": str(message),
                        "createdAt": utcnow().isoformat(),
                    }
                )
                trace.append(
                    {
                        "step": len(trace) + 1,
                        "action": "notification",
                        "notificationId": notification_id,
                        "message": str(message),
                        "status": "ok",
                    }
                )
                continue

            if "parallel" in action:
                branches = action.get("parallel") or []
                trace.append(
                    {
                        "step": len(trace) + 1,
                        "action": "parallel",
                        "branches": len(branches),
                        "status": "ok",
                    }
                )

                async def run_branch(branch_actions: list[dict[str, Any]]):
                    async with SessionLocal() as branch_session:
                        branch_trace: list[dict[str, Any]] = []
                        branch_ok = await self._run_actions(
                            branch_session,
                            branch_actions,
                            states,
                            branch_trace,
                            actor,
                            home_id,
                            dict(context),
                        )
                        return branch_trace, branch_ok

                results = await asyncio.gather(
                    *(run_branch(branch) for branch in branches)
                )
                for branch_trace, branch_ok in results:
                    for item in branch_trace:
                        item["step"] = len(trace) + 1
                        trace.append(item)
                    ok = ok and branch_ok
                continue

            if "scene" in action:
                from app.data.repositories import SceneRepository
                from app.strategy.scene_service import SceneService

                key = render_template(action.get("scene"), context)
                scene = None
                if home_id is not None:
                    scenes = await SceneRepository(session).list_by_home(home_id)
                    scene = next((item for item in scenes if item.key == key), None)
                if scene is None:
                    ok = False
                    trace.append(
                        {
                            "step": len(trace) + 1,
                            "action": "scene",
                            "scene": key,
                            "status": "failed",
                            "error": "场景不存在",
                        }
                    )
                else:
                    try:
                        await SceneService(session).start(scene.id, actor=actor)
                        trace.append(
                            {
                                "step": len(trace) + 1,
                                "action": "scene",
                                "scene": key,
                                "status": "ok",
                            }
                        )
                    except Exception as exc:  # noqa: BLE001
                        ok = False
                        trace.append(
                            {
                                "step": len(trace) + 1,
                                "action": "scene",
                                "scene": key,
                                "status": "failed",
                                "error": str(exc),
                            }
                        )
                continue

            service = action.get("service")
            target = render_template(action.get("target") or {}, context)
            if not isinstance(target, dict):
                target = {}
            entity_ids = _as_list(target.get("entity_id"))
            data = render_template(action.get("data") or {}, context)
            if not entity_ids:
                trace.append(
                    {
                        "step": len(trace) + 1,
                        "action": "service",
                        "service": service,
                        "status": "skipped",
                        "message": "未指定目标实体",
                    }
                )
                continue

            for entity_id in entity_ids:
                try:
                    await entity_service.command(str(entity_id), service, data, actor=actor)
                    trace.append(
                        {
                            "step": len(trace) + 1,
                            "action": "service",
                            "entityId": str(entity_id),
                            "service": service,
                            "data": data,
                            "status": "ok",
                        }
                    )
                except Exception as exc:  # noqa: BLE001
                    ok = False
                    trace.append(
                        {
                            "step": len(trace) + 1,
                            "action": "service",
                            "entityId": str(entity_id),
                            "service": service,
                            "status": "failed",
                            "error": str(exc),
                        }
                    )
            await session.commit()
        return ok

    async def _run_actions_with_retries(
        self,
        session: Any,
        actions: list[dict[str, Any]],
        states: dict[str, Any],
        trace: list[dict[str, Any]],
        actor: str,
        home_id: int | None = None,
        context: dict[str, Any] | None = None,
    ) -> bool:
        """Run the action sequence, retrying the whole sequence on failure.

        Linear backoff keeps the policy predictable: delay * (attempt + 1).
        Every retry is recorded in the trace so the history panel can explain
        what happened without a separate run row per attempt.
        """

        policy = retry_policy()
        attempts = policy["maxRetries"] + 1
        for attempt in range(attempts):
            ok = await self._run_actions(
                session, actions, states, trace, actor, home_id, context
            )
            if ok:
                if attempt > 0:
                    trace.append(
                        {
                            "step": len(trace) + 1,
                            "action": "retry",
                            "attempt": attempt,
                            "maxRetries": policy["maxRetries"],
                            "status": "ok",
                            "message": f"第 {attempt + 1} 次尝试成功",
                        }
                    )
                return True
            if attempt + 1 >= attempts:
                break
            delay = policy["delaySeconds"] * (attempt + 1)
            trace.append(
                {
                    "step": len(trace) + 1,
                    "action": "retry",
                    "attempt": attempt + 1,
                    "maxRetries": policy["maxRetries"],
                    "delay": delay,
                    "status": "retrying",
                    "message": (
                        f"第 {attempt + 1} 次执行失败，{delay:g}s 后重试"
                        if delay > 0
                        else f"第 {attempt + 1} 次执行失败，立即重试"
                    ),
                }
            )
            if delay > 0:
                await asyncio.sleep(delay)
        return False

    async def _execute(self, run_id: int, automation_id: int, actor: str) -> None:
        trace: list[dict[str, Any]] = []
        status = "ok"
        try:
            async with SessionLocal() as session:
                repo = AutomationRepository(session)
                automation = await repo.get(automation_id)
                run = await repo.get_run(run_id)
                if automation is None or run is None:
                    return

                context = {
                    "trigger": run.trigger or {},
                    "now": utcnow().isoformat(),
                }

                await manager.broadcast(
                    {
                        "type": "automation.run",
                        "runId": run_id,
                        "automationId": automation_id,
                        "name": automation.name,
                        "status": "running",
                        "message": "自动化触发",
                    }
                )

                entities = await EntityRepository(session).list_by_home(automation.home_id)
                states = {entity.entity_id: entity for entity in entities}
                context["states"] = states
                ok = await self._run_actions_with_retries(
                    session,
                    automation.actions or [],
                    states,
                    trace,
                    actor,
                    automation.home_id,
                    context,
                )
                if not ok:
                    status = "partial"

                run = await repo.get_run(run_id)
                if run is not None:
                    run.status = status
                    run.trace = trace
                    run.finished_at = utcnow()
                    await session.commit()

                await manager.broadcast(
                    {
                        "type": "automation.run",
                        "runId": run_id,
                        "automationId": automation_id,
                        "name": automation.name,
                        "status": status,
                        "trace": trace,
                    }
                )
        except Exception as exc:  # noqa: BLE001
            status = "failed"
            trace.append({"status": "failed", "error": str(exc)})
        finally:
            self._running.discard(automation_id)


    def status(self) -> dict[str, Any]:
        today = date.today()
        times = sun_times(
            today,
            settings.sun_latitude,
            settings.sun_longitude,
            tz_offset_hours=settings.sun_timezone_offset,
        )
        return {
            "lastTick": self.last_tick,
            "lastError": self.last_error,
            "running": sorted(self._running),
            "retry": retry_policy(),
            "pending": [
                {"automationId": automation_id, "key": key, "since": since.isoformat()}
                for (automation_id, key), since in self._since.items()
            ],
            "sun": {
                "date": today.isoformat(),
                "latitude": settings.sun_latitude,
                "longitude": settings.sun_longitude,
                "sunrise": times.sunrise.isoformat() if times.sunrise else None,
                "sunset": times.sunset.isoformat() if times.sunset else None,
            },
        }


async def automation_engine_loop() -> None:
    engine = automation_engine
    while True:
        try:
            await engine.tick()
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 - keep the engine alive
            pass
        await asyncio.sleep(2)


automation_engine = AutomationEngine()
