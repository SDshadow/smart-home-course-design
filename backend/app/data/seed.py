"""Idempotent demo seed data.

Creates one household, four rooms, smart device types + furniture templates,
a small demo floor plan, three scenes, three automation rules and settings.
"""

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.data.models import (
    AutomationRule,
    Device,
    EnvSample,
    Floorplan,
    Furniture,
    FurnitureType,
    Home,
    Room,
    Scene,
    User,
)


def _bool(label: str, default: bool = False, writable: bool = True) -> dict[str, Any]:
    return {"type": "bool", "label": label, "default": default, "writable": writable}


def _int(label: str, low: int, high: int, default: int, unit: str = "", writable: bool = True) -> dict[str, Any]:
    return {
        "type": "int",
        "label": label,
        "min": low,
        "max": high,
        "default": default,
        "unit": unit,
        "writable": writable,
    }


def _enum(label: str, values: list[str], default: str, writable: bool = True) -> dict[str, Any]:
    return {"type": "enum", "label": label, "values": values, "default": default, "writable": writable}


def _float(label: str, unit: str = "", writable: bool = False) -> dict[str, Any]:
    return {"type": "float", "label": label, "unit": unit, "writable": writable}


def _str(label: str, writable: bool = False) -> dict[str, Any]:
    return {"type": "string", "label": label, "writable": writable}


AC_CAPS = {
    "power": _bool("开关"),
    "mode": _enum("模式", ["cool", "heat", "fan", "auto", "dry"], "cool"),
    "target_temp": _int("目标温度", 16, 30, 26, "℃"),
    "fan_speed": _enum("风速", ["low", "mid", "high", "auto"], "auto"),
    "current_temp": _float("室内温度", "℃"),
    "indoor_humidity": _float("室内湿度", "%"),
    "status": _str("运行状态"),
}

LIGHT_CAPS = {
    "power": _bool("开关"),
    "brightness": _int("亮度", 0, 100, 80, "%"),
    "color_temp": _int("色温", 2700, 6500, 4000, "K"),
    "status": _str("运行状态"),
}

CURTAIN_CAPS = {
    "opening": _int("开合度", 0, 100, 0, "%"),
    "power": _bool("开关", writable=False),
    "status": _str("运行状态"),
}

DEHUMIDIFIER_CAPS = {
    "power": _bool("开关"),
    "target_humidity": _int("目标湿度", 30, 70, 55, "%"),
    "current_humidity": _float("当前湿度", "%"),
    "fan_speed": _enum("风速", ["low", "mid", "high", "auto"], "auto"),
    "status": _str("运行状态"),
}

TV_CAPS = {
    "power": _bool("开关"),
    "volume": _int("音量", 0, 100, 30, "%"),
    "input": _enum("信号源", ["hdmi1", "hdmi2", "cast"], "hdmi1"),
    "status": _str("运行状态"),
}

SOCKET_CAPS = {
    "power": _bool("开关"),
    "power_w": _float("功率", "W"),
    "status": _str("运行状态"),
}

SENSOR_CAPS = {
    "temperature": _float("温度", "℃"),
    "humidity": _float("湿度", "%"),
    "illuminance": _float("光照", "lx"),
    "occupancy": _bool("人体存在", writable=False),
}

DEVICE_TYPES: list[dict[str, Any]] = [
    {
        "key": "ac",
        "name": "空调",
        "category": "devices",
        "sub_type": "ac",
        "icon": "AC",
        "width": 90,
        "height": 30,
        "depth": 25,
        "color": "#E2E8F0",
        "capabilities": AC_CAPS,
        "model": {"shape": "box", "height": 25, "emissive": "power"},
    },
    {
        "key": "light",
        "name": "智能灯",
        "category": "lighting",
        "sub_type": "light",
        "icon": "LGT",
        "width": 50,
        "height": 50,
        "depth": 15,
        "color": "#FDE68A",
        "capabilities": LIGHT_CAPS,
        "model": {"shape": "cylinder", "height": 15, "emissive": "power"},
    },
    {
        "key": "curtain",
        "name": "智能窗帘",
        "category": "devices",
        "sub_type": "curtain",
        "icon": "CRT",
        "width": 120,
        "height": 10,
        "depth": 220,
        "color": "#BAE6FD",
        "capabilities": CURTAIN_CAPS,
        "model": {"shape": "curtain", "height": 220, "emissive": None},
    },
    {
        "key": "dehumidifier",
        "name": "除湿机",
        "category": "devices",
        "sub_type": "dehumidifier",
        "icon": "DHM",
        "width": 40,
        "height": 40,
        "depth": 70,
        "color": "#CBD5E1",
        "capabilities": DEHUMIDIFIER_CAPS,
        "model": {"shape": "box", "height": 70, "emissive": "power"},
    },
    {
        "key": "tv",
        "name": "智能电视",
        "category": "devices",
        "sub_type": "tv",
        "icon": "TV",
        "width": 140,
        "height": 20,
        "depth": 80,
        "color": "#1F2937",
        "capabilities": TV_CAPS,
        "model": {"shape": "box", "height": 80, "emissive": "power"},
    },
    {
        "key": "socket",
        "name": "智能插座",
        "category": "devices",
        "sub_type": "socket",
        "icon": "PLG",
        "width": 10,
        "height": 10,
        "depth": 5,
        "color": "#F8FAFC",
        "capabilities": SOCKET_CAPS,
        "model": {"shape": "box", "height": 5, "emissive": "power"},
    },
    {
        "key": "sensor",
        "name": "环境传感器",
        "category": "devices",
        "sub_type": "sensor",
        "icon": "SNS",
        "width": 12,
        "height": 12,
        "depth": 5,
        "color": "#A7F3D0",
        "capabilities": SENSOR_CAPS,
        "model": {"shape": "cylinder", "height": 5, "emissive": None},
    },
]

PLAIN_TYPES: list[dict[str, Any]] = [
    ("sofa", "沙发", "furniture", "sofa", "SOFA", 200, 80, 85, "#6366F1", 0),
    ("bed", "双人床", "furniture", "bed", "BED", 160, 200, 50, "#8B5CF6", 1),
    ("table", "餐桌", "furniture", "table", "TBL", 160, 90, 75, "#A16207", 2),
    ("chair", "椅子", "furniture", "chair", "CHR", 50, 50, 90, "#0D9488", 3),
    ("wardrobe", "衣柜", "furniture", "wardrobe", "WRD", 180, 60, 200, "#7C3AED", 4),
    ("tvunit", "电视柜", "furniture", "tvunit", "TVU", 180, 40, 55, "#374151", 5),
    ("desk", "书桌", "furniture", "desk", "DSK", 120, 60, 75, "#92400E", 6),
    ("bookshelf", "书架", "furniture", "bookshelf", "BKS", 120, 35, 180, "#78350F", 7),
    ("door", "单开门", "doors", "door", "DR", 90, 15, 210, "#92400E", 0),
    ("window", "窗户", "doors", "window", "WIN", 120, 10, 120, "#0EA5E9", 1),
    ("counter", "橱柜台面", "kitchen", "counter", "CTR", 240, 60, 90, "#57534E", 0),
    ("fridge", "冰箱", "kitchen", "fridge", "FRG", 70, 70, 180, "#E5E7EB", 1),
    ("stove", "灶台", "kitchen", "stove", "STV", 60, 60, 90, "#1F2937", 2),
    ("sink", "水槽", "kitchen", "sink", "SNK", 60, 50, 85, "#9CA3AF", 3),
    ("bathtub", "浴缸", "bathroom", "bathtub", "BTH", 170, 75, 60, "#E0F2FE", 0),
    ("toilet", "马桶", "bathroom", "toilet", "WC", 40, 65, 40, "#F3F4F6", 1),
    ("basin", "洗手台", "bathroom", "basin", "BSN", 55, 45, 85, "#DBEAFE", 2),
    ("shower", "淋浴", "bathroom", "shower", "SHR", 90, 90, 210, "#BAE6FD", 3),
    ("floor", "地板", "materials", "floor", "FLR", 200, 200, 5, "#E2E8F0", 0),
    ("planter", "绿植", "materials", "planter", "PLT", 60, 60, 80, "#166534", 1),
]


def _demo_floorplan(rooms: dict[str, int]) -> dict[str, Any]:
    objects: list[dict[str, Any]] = [
        {"id": "w1", "type": "wall", "start": [0, 0], "end": [500, 0], "depth": 15, "zIndex": 0},
        {"id": "w2", "type": "wall", "start": [500, 0], "end": [500, 400], "depth": 15, "zIndex": 1},
        {"id": "w3", "type": "wall", "start": [500, 400], "end": [0, 400], "depth": 15, "zIndex": 2},
        {"id": "w4", "type": "wall", "start": [0, 400], "end": [0, 0], "depth": 15, "zIndex": 3},
        {"id": "w5", "type": "wall", "start": [300, 0], "end": [300, 400], "depth": 15, "zIndex": 4},
        {"id": "w6", "type": "wall", "start": [300, 250], "end": [500, 250], "depth": 15, "zIndex": 5},
        {
            "id": "door-1",
            "type": "door",
            "subType": "door",
            "name": "客厅门",
            "x": 300,
            "y": 160,
            "width": 90,
            "height": 15,
            "depth": 210,
            "rotation": 90,
            "color": "#92400E",
            "attachedTo": "w5",
            "roomId": rooms["客厅"],
            "zIndex": 6,
        },
        {
            "id": "sofa-1",
            "type": "furniture",
            "subType": "sofa",
            "name": "客厅沙发",
            "x": 150,
            "y": 330,
            "width": 200,
            "height": 80,
            "depth": 85,
            "rotation": 0,
            "color": "#6366F1",
            "roomId": rooms["客厅"],
            "zIndex": 7,
        },
        {
            "id": "bed-1",
            "type": "furniture",
            "subType": "bed",
            "name": "主卧床",
            "x": 400,
            "y": 120,
            "width": 160,
            "height": 200,
            "depth": 50,
            "rotation": 0,
            "color": "#8B5CF6",
            "roomId": rooms["主卧"],
            "zIndex": 8,
        },
        {
            "id": "desk-1",
            "type": "furniture",
            "subType": "desk",
            "name": "书桌",
            "x": 400,
            "y": 340,
            "width": 120,
            "height": 60,
            "depth": 75,
            "rotation": 0,
            "color": "#92400E",
            "roomId": rooms["书房"],
            "zIndex": 9,
        },
        {
            "id": "ac-1",
            "type": "furniture",
            "subType": "ac",
            "name": "客厅空调",
            "x": 150,
            "y": 40,
            "width": 90,
            "height": 30,
            "depth": 25,
            "rotation": 0,
            "color": "#E2E8F0",
            "roomId": rooms["客厅"],
            "zIndex": 10,
        },
        {
            "id": "light-1",
            "type": "furniture",
            "subType": "light",
            "name": "客厅主灯",
            "x": 150,
            "y": 210,
            "width": 50,
            "height": 50,
            "depth": 15,
            "rotation": 0,
            "color": "#FDE68A",
            "roomId": rooms["客厅"],
            "zIndex": 11,
        },
        {
            "id": "curtain-1",
            "type": "furniture",
            "subType": "curtain",
            "name": "客厅窗帘",
            "x": 480,
            "y": 120,
            "width": 120,
            "height": 10,
            "depth": 220,
            "rotation": 90,
            "color": "#BAE6FD",
            "attachedTo": "w2",
            "roomId": rooms["客厅"],
            "zIndex": 12,
        },
        {
            "id": "dehumidifier-1",
            "type": "furniture",
            "subType": "dehumidifier",
            "name": "客厅除湿机",
            "x": 60,
            "y": 60,
            "width": 40,
            "height": 40,
            "depth": 70,
            "rotation": 0,
            "color": "#CBD5E1",
            "roomId": rooms["客厅"],
            "zIndex": 13,
        },
        {
            "id": "light-2",
            "type": "furniture",
            "subType": "light",
            "name": "主卧灯",
            "x": 400,
            "y": 40,
            "width": 50,
            "height": 50,
            "depth": 15,
            "rotation": 0,
            "color": "#FDE68A",
            "roomId": rooms["主卧"],
            "zIndex": 14,
        },
        {
            "id": "light-3",
            "type": "furniture",
            "subType": "light",
            "name": "书房灯",
            "x": 430,
            "y": 340,
            "width": 50,
            "height": 50,
            "depth": 15,
            "rotation": 0,
            "color": "#FDE68A",
            "roomId": rooms["书房"],
            "zIndex": 15,
        },
    ]
    return {"version": 1, "objects": objects}


DEMO_DEVICES: dict[str, dict[str, Any]] = {
    "ac-1": {
        "type_key": "ac",
        "name": "客厅空调",
        "state": {
            "power": False,
            "mode": "cool",
            "target_temp": 26,
            "fan_speed": "auto",
            "current_temp": 31.5,
            "indoor_humidity": 72.0,
            "status": "off",
        },
    },
    "light-1": {
        "type_key": "light",
        "name": "客厅主灯",
        "state": {"power": False, "brightness": 80, "color_temp": 4000, "status": "off"},
    },
    "light-2": {
        "type_key": "light",
        "name": "主卧灯",
        "state": {"power": False, "brightness": 60, "color_temp": 4000, "status": "off"},
    },
    "light-3": {
        "type_key": "light",
        "name": "书房灯",
        "state": {"power": False, "brightness": 70, "color_temp": 4000, "status": "off"},
    },
    "curtain-1": {
        "type_key": "curtain",
        "name": "客厅窗帘",
        "state": {"opening": 0, "power": False, "status": "closed"},
    },
    "dehumidifier-1": {
        "type_key": "dehumidifier",
        "name": "客厅除湿机",
        "state": {
            "power": False,
            "target_humidity": 55,
            "current_humidity": 72.0,
            "fan_speed": "auto",
            "status": "off",
        },
    },
}


SCENES: list[dict[str, Any]] = [
    {
        "key": "home",
        "name": "回家模式",
        "icon": "home",
        "description": "开灯、拉开窗帘、按舒适模型启动空调",
        "priority": 50,
        "actions": [
            {"target": {"room": "客厅", "type": "curtain"}, "capability": "opening", "value": 100},
            {"target": {"room": "客厅", "type": "light"}, "capability": "power", "value": True},
            {"target": {"room": "客厅", "type": "light"}, "capability": "brightness", "value": 80},
            {"target": {"room": "客厅", "type": "ac"}, "capability": "power", "value": True},
            {"target": {"room": "客厅", "type": "ac"}, "capability": "target_temp", "value": "auto"},
            {"target": {"room": "主卧", "type": "light"}, "capability": "power", "value": True},
            {"target": {"room": "书房", "type": "light"}, "capability": "power", "value": True},
        ],
    },
    {
        "key": "away",
        "name": "离家模式",
        "icon": "logout",
        "description": "关闭全部灯光与空调，合上窗帘",
        "priority": 60,
        "actions": [
            {"target": {"type": "light"}, "capability": "power", "value": False},
            {"target": {"room": "客厅", "type": "ac"}, "capability": "power", "value": False},
            {"target": {"room": "客厅", "type": "curtain"}, "capability": "opening", "value": 0},
            {"target": {"room": "客厅", "type": "dehumidifier"}, "capability": "power", "value": False},
        ],
    },
    {
        "key": "sleep",
        "name": "睡眠模式",
        "icon": "moon",
        "description": "客厅熄灯、主卧夜灯、空调低速运行",
        "priority": 55,
        "actions": [
            {"target": {"room": "客厅", "type": "light"}, "capability": "power", "value": False},
            {"target": {"room": "书房", "type": "light"}, "capability": "power", "value": False},
            {"target": {"room": "主卧", "type": "light"}, "capability": "power", "value": True},
            {"target": {"room": "主卧", "type": "light"}, "capability": "brightness", "value": 15},
            {"target": {"room": "主卧", "type": "light"}, "capability": "color_temp", "value": 2700},
            {"target": {"room": "客厅", "type": "ac"}, "capability": "target_temp", "value": "auto"},
            {"target": {"room": "客厅", "type": "ac"}, "capability": "fan_speed", "value": "low"},
            {"target": {"room": "客厅", "type": "curtain"}, "capability": "opening", "value": 0},
        ],
    },
]


RULES: list[dict[str, Any]] = [
    {
        "key": "humidity_guard",
        "name": "高湿自动除湿",
        "priority": 90,
        "condition": {"all": [{"sensor": "humidity", "op": "gt", "value": 65}]},
        "actions": [
            {"target": {"room": "$room", "type": "dehumidifier"}, "capability": "power", "value": True},
            {"target": {"room": "$room", "type": "dehumidifier"}, "capability": "target_humidity", "value": 55},
        ],
        "cooldown_s": 120,
        "override_ttl_s": 1800,
    },
    {
        "key": "dark_occupied",
        "name": "光线不足且有人自动开灯",
        "priority": 60,
        "condition": {
            "all": [
                {"sensor": "illuminance", "op": "lt", "value": 120},
                {"sensor": "occupancy", "op": "eq", "value": True},
            ]
        },
        "actions": [
            {"target": {"room": "$room", "type": "light"}, "capability": "power", "value": True},
            {"target": {"room": "$room", "type": "light"}, "capability": "brightness", "value": 70},
        ],
        "cooldown_s": 60,
        "override_ttl_s": 1800,
    },
    {
        "key": "empty_off",
        "name": "无人自动关灯",
        "priority": 40,
        "condition": {"all": [{"sensor": "occupancy", "op": "eq", "value": False}]},
        "actions": [
            {"target": {"room": "$room", "type": "light"}, "capability": "power", "value": False},
        ],
        "cooldown_s": 120,
        "override_ttl_s": 1800,
    },
]


async def _exists(session: AsyncSession, model: Any) -> bool:
    return await session.scalar(select(model).limit(1)) is not None


async def ensure_seed(session: AsyncSession) -> None:
    if await _exists(session, User):
        return

    admin = User(
        username="admin",
        password_hash=hash_password("admin123"),
        display_name="家庭管理员",
        role="admin",
    )
    member = User(
        username="member",
        password_hash=hash_password("member123"),
        display_name="家庭成员",
        role="member",
    )
    session.add_all([admin, member])
    await session.flush()

    home = Home(name="演示家庭", owner_id=admin.id, area_m2=96)
    session.add(home)
    await session.flush()

    room_names = ["客厅", "主卧", "书房", "厨房"]
    rooms: dict[str, int] = {}
    for index, name in enumerate(room_names):
        room = Room(home_id=home.id, name=name, sort_order=index)
        session.add(room)
        await session.flush()
        rooms[name] = room.id

    for index, item in enumerate(DEVICE_TYPES):
        session.add(FurnitureType(sort_order=index, price=0, **item))  # type: ignore[arg-type]

    for key, name, category, sub_type, icon, width, height, depth, color, order in PLAIN_TYPES:
        session.add(
            FurnitureType(
                key=key,
                name=name,
                category=category,
                sub_type=sub_type,
                icon=icon,
                width=width,
                height=height,
                depth=depth,
                color=color,
                sort_order=order,
                price=0,
            )
        )
    await session.flush()

    floorplan = Floorplan(home_id=home.id, revision=1, data=_demo_floorplan(rooms))
    session.add(floorplan)

    type_map = {
        item.key: item
        for item in await session.scalars(select(FurnitureType))
    }

    for obj in floorplan.data.get("objects", []):
        if obj.get("type") == "wall":
            continue
        type_key = obj.get("subType") or obj.get("type")
        type_row = type_map.get(type_key)
        furniture = Furniture(
            home_id=home.id,
            object_id=obj["id"],
            room_id=obj.get("roomId"),
            type_key=type_key,
            name=obj.get("name") or (type_row.name if type_row else type_key),
            x=obj.get("x", 0),
            y=obj.get("y", 0),
            rotation=obj.get("rotation", 0),
            width=obj.get("width", 100),
            height=obj.get("height", 100),
            depth=obj.get("depth", 80),
            props={},
        )
        session.add(furniture)
        await session.flush()

        demo = DEMO_DEVICES.get(obj["id"])
        if demo:
            session.add(
                Device(
                    home_id=home.id,
                    room_id=obj.get("roomId"),
                    furniture_id=furniture.id,
                    object_id=obj["id"],
                    type_key=demo["type_key"],
                    name=demo["name"],
                    online=True,
                    state=demo["state"],
                )
            )

    for scene in SCENES:
        session.add(Scene(home_id=home.id, **scene))

    for rule in RULES:
        session.add(AutomationRule(home_id=home.id, **rule))

    now = datetime.now(timezone.utc)
    month = now.month
    for name, room_id in rooms.items():
        session.add(
            EnvSample(
                home_id=home.id,
                room_id=room_id,
                temperature=31.2 if name == "客厅" else 30.4,
                humidity=72.0 if name == "客厅" else 66.0,
                illuminance=45.0 if name == "客厅" else 80.0,
                occupancy=name == "客厅",
                outdoor_temp=34.0,
                ts=now,
            )
        )

    from app.data.models import AppSetting

    settings_rows = {
        "comfort": {
            "summer_range": [24, 28],
            "winter_range": [18, 22],
            "hysteresis": 1.0,
            "humidity_coeff": 0.04,
            "transition_outdoor": [16, 26],
            "ac_min": 16,
            "ac_max": 30,
        },
        "environment": {
            "outdoor_temp": 34.0,
            "outdoor_humidity": 68.0,
            "month": month,
            "auto_occupancy": True,
            "seed": 42,
            "override": {},
        },
    }
    for key, value in settings_rows.items():
        session.add(AppSetting(key=key, value=value))

    await session.commit()
