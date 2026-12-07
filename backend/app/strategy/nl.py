"""E3: natural language intent parsing with a deterministic fallback.

The LLM path is optional (environment variables). When it is unavailable the
keyword parser below always works, which keeps the demo independent of network.
"""

import json
import re
from typing import Any

import httpx

from app.core.config import settings

ROOM_ALIASES = {
    "客厅": ["客厅", "起居室", "客堂"],
    "主卧": ["主卧", "卧室", "主卧室"],
    "书房": ["书房", "工作室"],
    "厨房": ["厨房"],
}

TYPE_ALIASES = {
    "ac": ["空调", "冷气"],
    "light": ["灯光", "照明", "台灯", "灯"],
    "curtain": ["窗帘"],
    "dehumidifier": ["除湿机", "除湿器", "抽湿机"],
    "humidifier": ["加湿器"],
    "tv": ["电视"],
    "socket": ["插座"],
    "sensor": ["传感器"],
}

CAPABILITY_LABELS = {
    "power": "开关",
    "target_temp": "目标温度",
    "brightness": "亮度",
    "color_temp": "色温",
    "opening": "开合度",
    "volume": "音量",
    "fan_speed": "风速",
    "target_humidity": "目标湿度",
    "input": "信号源",
}

# 能力 → 设备类型：说了“温度/亮度”却没点名设备时，用能力反推目标类型，
# 避免把“把温度调到26度”误判成“关闭所有设备”。
TYPE_BY_CAPABILITY = {
    "target_temp": "ac",
    "fan_speed": "ac",
    "target_humidity": "dehumidifier",
    "brightness": "light",
    "color_temp": "light",
    "volume": "tv",
    "opening": "curtain",
}

ON_WORDS = ("打开", "开启", "启动", "开")
OFF_WORDS = ("关闭", "关上", "停止", "关掉", "关")


def _find_room(text: str) -> str | None:
    for room, aliases in ROOM_ALIASES.items():
        if any(alias in text for alias in aliases):
            return room
    return None


def _find_type(text: str) -> str | None:
    best: tuple[int, str] | None = None
    for type_key, aliases in TYPE_ALIASES.items():
        for alias in aliases:
            if alias in text and (best is None or len(alias) > best[0]):
                best = (len(alias), type_key)
    return best[1] if best else None


def _number(text: str, default: int | None = None) -> int | None:
    match = re.search(r"(\d{1,3})", text)
    return int(match.group(1)) if match else default


def parse_intent(text: str, room_hint: str | None = None) -> dict[str, Any]:
    raw = text.strip()
    room = _find_room(raw) or room_hint
    type_key = _find_type(raw)

    capability = "power"
    value: Any = True
    note = ""

    if "湿度" in raw:
        capability = "target_humidity"
        value = _number(raw, 55)
        if type_key is None:
            type_key = "dehumidifier"
    elif any(word in raw for word in ("温度", "度", "℃")):
        capability = "target_temp"
        value = _number(raw, 26)
    elif any(word in raw for word in ("调暗", "暗一点", "暗些", "太亮")):
        capability = "brightness"
        value = 30
    elif any(word in raw for word in ("调亮", "亮一点", "亮些", "太暗")):
        capability = "brightness"
        value = 90
    elif "亮度" in raw:
        capability = "brightness"
        value = _number(raw, 80)
    elif "色温" in raw:
        capability = "color_temp"
        value = _number(raw, 4000)
    elif "音量" in raw:
        capability = "volume"
        value = _number(raw, 30)
    elif "风速" in raw:
        capability = "fan_speed"
        if any(word in raw for word in ("低", "小")):
            value = "low"
        elif any(word in raw for word in ("中",)):
            value = "mid"
        elif any(word in raw for word in ("高", "大")):
            value = "high"
        else:
            value = "auto"
    elif type_key == "curtain" and any(word in raw for word in ("打开", "拉开", "开启")):
        capability = "opening"
        value = 100
    elif type_key == "curtain" and any(word in raw for word in ("关闭", "拉上", "合上")):
        capability = "opening"
        value = 0
    elif any(word in raw for word in ("关闭", "关上", "停止", "关掉", "关")):
        capability = "power"
        value = False
    elif any(word in raw for word in ("打开", "开启", "启动", "开")):
        capability = "power"
        value = True
    else:
        capability = "power"
        value = True

    if type_key == "light" and capability == "power" and "亮度" in raw:
        capability = "brightness"

    if type_key is None and capability in TYPE_BY_CAPABILITY:
        type_key = TYPE_BY_CAPABILITY[capability]
        note = "（按能力推断设备类型）"

    explicit_direction = any(word in raw for word in ON_WORDS + OFF_WORDS)
    ambiguous = capability == "power" and not explicit_direction
    if ambiguous:
        note = "（未识别开关方向，默认开启，请确认）"

    needs_confirmation = (
        ambiguous
        or (type_key is None and value is False)
        or (any(word in raw for word in ("所有", "全部")) and type_key is not None)
    )
    confidence = 0.9 if (room and type_key) else (0.75 if type_key else 0.5)

    label = CAPABILITY_LABELS.get(capability, capability)
    room_text = room or "全部房间"
    type_text = type_key or "全部设备"
    explanation = f"解析结果：{room_text} / {type_text} / {label} → {value}{note}"

    return {
        "intent": {
            "room": room,
            "type": type_key,
            "capability": capability,
            "value": value,
        },
        "confidence": confidence,
        "needsConfirmation": needs_confirmation,
        "explanation": explanation,
        "source": "keyword",
    }


async def _llm_parse(text: str) -> dict[str, Any] | None:
    if not settings.llm_base_url or not settings.llm_api_key:
        return None

    prompt = (
        "你是智能家居意图解析器。把用户的话解析为 JSON，字段："
        "room(客厅/主卧/书房/厨房或null), type(ac/light/curtain/dehumidifier/humidifier/tv/socket或null), "
        "capability(power/target_temp/brightness/color_temp/opening/volume/fan_speed/target_humidity), value。"
        f"只输出 JSON，不要解释。用户：{text}"
    )
    url = settings.llm_base_url.rstrip("/") + "/chat/completions"
    try:
        async with httpx.AsyncClient(timeout=6) as client:
            response = await client.post(
                url,
                headers={"Authorization": f"Bearer {settings.llm_api_key}"},
                json={
                    "model": settings.llm_model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0,
                },
            )
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
            data = json.loads(content)
            return {
                "intent": {
                    "room": data.get("room"),
                    "type": data.get("type"),
                    "capability": data.get("capability", "power"),
                    "value": data.get("value"),
                },
                "confidence": 0.95,
                "needsConfirmation": data.get("type") is None and data.get("value") is False,
                "explanation": "由大模型解析",
                "source": "llm",
            }
    except Exception:  # noqa: BLE001 - any LLM failure falls back to keywords
        return None


async def parse(text: str, room_hint: str | None = None) -> dict[str, Any]:
    result = await _llm_parse(text)
    if result is not None:
        return result
    return parse_intent(text, room_hint)
