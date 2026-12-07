"""Assist dialogue service with persisted multi-turn context.

Each conversation remembers the last explicit room/type so follow-ups such as
"调到24度" can reuse the previously discussed air conditioner. Global commands
containing 所有/全部 deliberately skip context inheritance to keep the existing
multi-device confirmation behaviour.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.data.models import Conversation, ConversationMessage, utcnow
from app.data.repositories import ConversationRepository
from app.strategy import nl
from app.strategy.disambiguation import (
    load_inventory,
    public_resolution,
    resolve_targets,
)
from app.strategy.intents import resolve_intent

TYPE_LABELS = {
    "ac": "空调",
    "light": "灯光",
    "curtain": "窗帘",
    "dehumidifier": "除湿机",
    "humidifier": "加湿器",
    "tv": "电视",
    "socket": "插座",
    "sensor": "传感器",
}

GLOBAL_WORDS = ("所有", "全部")


def merge_context(
    parsed: dict[str, Any],
    context: dict[str, Any],
    text: str,
) -> tuple[dict[str, Any], list[str]]:
    """Fill missing room/type slots from the conversation context."""

    intent = dict(parsed.get("intent") or {})
    used: list[str] = []
    if not any(word in text for word in GLOBAL_WORDS):
        for key in ("room", "type"):
            if not intent.get(key) and context.get(key):
                intent[key] = context[key]
                used.append(key)

    hass_intent = resolve_intent(
        intent.get("capability", "power"),
        intent.get("value"),
        intent.get("type"),
        intent.get("room"),
    )
    hass_intent["dangerous"] = bool(parsed.get("needsConfirmation"))
    merged = {
        **parsed,
        "intent": intent,
        "hassIntent": hass_intent,
        "usedContext": used,
        "followUp": bool(used),
    }
    return merged, used


def build_reply(
    intent: dict[str, Any],
    hass_intent: dict[str, Any],
    resolution: dict[str, Any] | None = None,
) -> str:
    room = intent.get("room") or "全部房间"
    type_key = intent.get("type")
    type_label = TYPE_LABELS.get(type_key or "", type_key or "设备")
    value = intent.get("value")
    name = hass_intent.get("name")

    if resolution and resolution.get("requiresDisambiguation"):
        choices = "、".join(
            f"{candidate['deviceName']}（{candidate.get('roomName') or '未分配'}）"
            for candidate in resolution.get("candidates", [])[:5]
        )
        return f"找到多个匹配设备：{choices}。请指定房间或设备名称。"

    if name == "HassTurnOn":
        reply = f"好的，打开{room}的{type_label}"
    elif name == "HassTurnOff":
        reply = f"好的，关闭{room}的{type_label}"
    elif name == "HassSetTemperature":
        reply = f"好的，把{room}的{type_label}目标温度调到 {value}℃"
    elif name == "HassSetBrightness":
        reply = f"好的，把{room}的{type_label}亮度调到 {value}%"
    elif name == "HassSetHumidity":
        reply = f"好的，把{room}的{type_label}目标湿度调到 {value}%"
    elif name == "HassSetVolume":
        reply = f"好的，把{room}的{type_label}音量调到 {value}%"
    elif name == "HassSetPosition":
        reply = f"好的，把{room}的{type_label}开合度调到 {value}%"
    elif name == "HassSetFanSpeed":
        reply = f"好的，把{room}的{type_label}风速设为 {value}"
    else:
        reply = f"已理解：{room} / {type_label} → {value}"

    if hass_intent.get("dangerous"):
        reply += "（该指令影响多个设备，需要确认后执行）"
    return reply


async def create_conversation(
    session: AsyncSession,
    *,
    home_id: int,
    user_id: int | None,
    title: str = "新的对话",
) -> Conversation:
    return await ConversationRepository(session).create(
        home_id=home_id,
        user_id=user_id,
        title=(title.strip() or "新的对话")[:128],
    )


async def handle_message(
    session: AsyncSession,
    conversation: Conversation,
    *,
    text: str,
    room_hint: str | None = None,
) -> dict[str, Any]:
    parsed = await nl.parse(text, room_hint)
    merged, used = merge_context(parsed, conversation.context or {}, text)
    intent = merged["intent"]
    hass_intent = merged["hassIntent"]

    inventory = await load_inventory(session, conversation.home_id)
    resolution = resolve_targets(text, intent, inventory)
    public = public_resolution(resolution)
    reply = build_reply(intent, hass_intent, resolution)

    repo = ConversationRepository(session)
    user_message = await repo.add_message(
        conversation.id,
        role="user",
        text=text,
        payload={"parsed": parsed},
    )
    assistant_message = await repo.add_message(
        conversation.id,
        role="assistant",
        text=reply,
        payload={
            "parsed": merged,
            "usedContext": used,
            "hassIntent": hass_intent,
            "resolution": public,
        },
    )

    context = dict(conversation.context or {})
    context.update(
        {
            "room": intent.get("room"),
            "type": intent.get("type"),
            "capability": intent.get("capability"),
            "value": intent.get("value"),
            "intent": hass_intent.get("name"),
        }
    )
    conversation.context = context
    conversation.updated_at = utcnow()
    await session.flush()

    return {
        "conversationId": conversation.id,
        "reply": reply,
        "parsed": merged,
        "usedContext": used,
        "followUp": bool(used),
        "resolution": public,
        "context": context,
        "userMessage": serialize_message(user_message),
        "assistantMessage": serialize_message(assistant_message),
    }


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def serialize_message(message: ConversationMessage) -> dict[str, Any]:
    return {
        "id": message.id,
        "role": message.role,
        "text": message.text,
        "payload": message.payload or {},
        "createdAt": _iso(message.created_at),
    }


def serialize_conversation(conversation: Conversation) -> dict[str, Any]:
    return {
        "id": conversation.id,
        "title": conversation.title,
        "context": conversation.context or {},
        "createdAt": _iso(conversation.created_at),
        "updatedAt": _iso(conversation.updated_at),
    }
