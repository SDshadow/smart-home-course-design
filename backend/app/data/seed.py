"""Idempotent demo seed data.

Creates one household, eleven areas, smart device types + furniture
templates, the user-adjusted irregular demo floor plan (equipment platform,
two secondary bedrooms, dining, kitchen, two bathrooms, master bedroom,
living room, entry and balcony), five scenes, automation rules and settings.
"""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.data.models import (
    AppSetting,
    Automation,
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

VACUUM_CAPS = {
    "action": _enum("操作", ["start", "pause", "resume", "dock"], "start"),
    "status": _str("运行状态"),
    "statusLabel": _str("状态说明"),
    "battery": _float("电量", "%"),
    "coverage": _float("清扫覆盖率", "%"),
    "cleanedAreaM2": _float("已清扫面积", "m²"),
    "totalAreaM2": _float("可清扫面积", "m²"),
    "distanceM": _float("已行驶距离", "m"),
    "durationS": _float("已运行时长", "s"),
    "progress": _float("任务进度", "%"),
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
    {
        "key": "vacuum",
        "name": "扫地机器人",
        "category": "devices",
        "sub_type": "vacuum",
        "icon": "VAC",
        "width": 35,
        "height": 35,
        "depth": 10,
        "color": "#1F2937",
        "capabilities": VACUUM_CAPS,
        "model": {"shape": "cylinder", "height": 10, "emissive": None},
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


DEMO_ROOMS: list[str] = [
    "设备平台",
    "次卧1",
    "餐厅",
    "厨房",
    "卫生间1",
    "卫生间2",
    "主卧",
    "客厅",
    "玄关",
    "次卧2",
    "阳台",
]

DEMO_LAYOUT_VERSION = 11

def _demo_floorplan(rooms: dict[str, int]) -> dict[str, Any]:
    """Load the user-adjusted demo layout and map room names to seed ids."""
    path = Path(__file__).with_name("demo_floorplan_user.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    objects = data.get("objects", [])
    for obj in objects:
        room_name = obj.pop("roomName", None)
        if room_name and room_name in rooms:
            obj["roomId"] = rooms[room_name]
        else:
            obj.pop("roomId", None)
    return {"version": data.get("version", 1), "objects": objects}


DEMO_DEVICES: dict[str, dict[str, Any]] = {
    "light-1": {
        "type_key": "light",
        "name": "客厅主灯",
        "state": {"power": False, "brightness": 80, "color_temp": 4000, "status": "off"},
    },
    "light-2": {
        "type_key": "light",
        "name": "主卧主灯",
        "state": {"power": False, "brightness": 60, "color_temp": 4000, "status": "off"},
    },
    "light-3": {
        "type_key": "light",
        "name": "次卧1主灯",
        "state": {"power": False, "brightness": 60, "color_temp": 4000, "status": "off"},
    },
    "light-4": {
        "type_key": "light",
        "name": "厨房主灯",
        "state": {"power": False, "brightness": 80, "color_temp": 4500, "status": "off"},
    },
    "light-5": {
        "type_key": "light",
        "name": "餐厅吊灯",
        "state": {"power": False, "brightness": 75, "color_temp": 3500, "status": "off"},
    },
    "light-6": {
        "type_key": "light",
        "name": "次卧2主灯",
        "state": {"power": False, "brightness": 60, "color_temp": 4000, "status": "off"},
    },
    "light-7": {
        "type_key": "light",
        "name": "玄关灯",
        "state": {"power": False, "brightness": 60, "color_temp": 4000, "status": "off"},
    },
    "light-8": {
        "type_key": "light",
        "name": "卫生间1灯",
        "state": {"power": False, "brightness": 70, "color_temp": 4500, "status": "off"},
    },
    "light-9": {
        "type_key": "light",
        "name": "卫生间2灯",
        "state": {"power": False, "brightness": 70, "color_temp": 4500, "status": "off"},
    },
    "light-10": {
        "type_key": "light",
        "name": "阳台灯",
        "state": {"power": False, "brightness": 60, "color_temp": 4500, "status": "off"},
    },
    "light-11": {
        "type_key": "light",
        "name": "设备平台灯",
        "state": {"power": False, "brightness": 50, "color_temp": 4500, "status": "off"},
    },
    "ac-1": {
        "type_key": "ac",
        "name": "客厅立式空调",
        "state": {"power": False, "mode": "cool", "target_temp": 26, "fan_speed": "auto",
                  "current_temp": 28.5, "indoor_humidity": 56.0, "status": "off"},
    },
    "ac-2": {
        "type_key": "ac",
        "name": "主卧空调",
        "state": {"power": False, "mode": "cool", "target_temp": 26, "fan_speed": "auto",
                  "current_temp": 29.0, "indoor_humidity": 56.0, "status": "off"},
    },
    "ac-3": {
        "type_key": "ac",
        "name": "次卧1空调",
        "state": {"power": False, "mode": "cool", "target_temp": 26, "fan_speed": "auto",
                  "current_temp": 29.0, "indoor_humidity": 56.0, "status": "off"},
    },
    "ac-4": {
        "type_key": "ac",
        "name": "次卧2空调",
        "state": {"power": False, "mode": "cool", "target_temp": 26, "fan_speed": "auto",
                  "current_temp": 28.5, "indoor_humidity": 57.0, "status": "off"},
    },
    "curtain-1": {
        "type_key": "curtain",
        "name": "次卧1窗帘",
        "state": {"opening": 0, "power": False, "status": "closed"},
    },
    "curtain-2": {
        "type_key": "curtain",
        "name": "主卧窗帘",
        "state": {"opening": 0, "power": False, "status": "closed"},
    },
    "curtain-3": {
        "type_key": "curtain",
        "name": "客厅窗帘",
        "state": {"opening": 0, "power": False, "status": "closed"},
    },
    "curtain-4": {
        "type_key": "curtain",
        "name": "次卧2窗帘",
        "state": {"opening": 0, "power": False, "status": "closed"},
    },
    "curtain-5": {
        "type_key": "curtain",
        "name": "餐厅窗帘",
        "state": {"opening": 0, "power": False, "status": "closed"},
    },
    "sensor-1": {
        "type_key": "sensor",
        "name": "客厅环境传感器",
        "state": {"temperature": 29.5, "humidity": 58.0, "illuminance": 320.0, "occupancy": True},
    },
    "sensor-2": {
        "type_key": "sensor",
        "name": "阳台传感器",
        "state": {"temperature": 31.0, "humidity": 60.0, "illuminance": 520.0, "occupancy": False},
    },
    "sensor-3": {
        "type_key": "sensor",
        "name": "卫生间1传感器",
        "state": {"temperature": 28.0, "humidity": 65.0, "illuminance": 210.0, "occupancy": False},
    },
    "sensor-4": {
        "type_key": "sensor",
        "name": "卫生间2传感器",
        "state": {"temperature": 28.0, "humidity": 66.0, "illuminance": 200.0, "occupancy": False},
    },
    "socket-1": {
        "type_key": "socket",
        "name": "电视柜插座",
        "state": {"power": False, "power_w": 0, "status": "off"},
    },
    "socket-2": {
        "type_key": "socket",
        "name": "厨房插座",
        "state": {"power": False, "power_w": 0, "status": "off"},
    },
    "socket-3": {
        "type_key": "socket",
        "name": "主卧插座",
        "state": {"power": False, "power_w": 0, "status": "off"},
    },
    "socket-4": {
        "type_key": "socket",
        "name": "次卧2插座",
        "state": {"power": False, "power_w": 0, "status": "off"},
    },
    "socket-5": {
        "type_key": "socket",
        "name": "玄关插座",
        "state": {"power": False, "power_w": 0, "status": "off"},
    },
    "socket-6": {
        "type_key": "socket",
        "name": "设备平台插座",
        "state": {"power": False, "power_w": 0, "status": "off"},
    },
    "socket-7": {
        "type_key": "socket",
        "name": "阳台插座",
        "state": {"power": False, "power_w": 0, "status": "off"},
    },
    "tv-1": {
        "type_key": "tv",
        "name": "客厅电视",
        "state": {"power": False, "volume": 25, "input": "hdmi1", "status": "off"},
    },
    "dehumidifier-1": {
        "type_key": "dehumidifier",
        "name": "客厅除湿机",
        "state": {"power": False, "target_humidity": 55, "current_humidity": 58.0,
                  "fan_speed": "auto", "status": "off"},
    },
    "equip-ac": {
        "type_key": "ac",
        "name": "设备平台空调外机",
        "state": {"power": False, "mode": "cool", "target_temp": 26, "fan_speed": "auto",
                  "current_temp": 30.0, "indoor_humidity": 55.0, "status": "off"},
    },
    "socket-bed1": {
        "type_key": "socket",
        "name": "次卧1插座",
        "state": {"power": False, "power_w": 0, "status": "off"},
    },
    "socket-dining": {
        "type_key": "socket",
        "name": "餐厅插座",
        "state": {"power": False, "power_w": 0, "status": "off"},
    },
    "sensor-dining": {
        "type_key": "sensor",
        "name": "餐厅传感器",
        "state": {"temperature": 29.5, "humidity": 58.0, "illuminance": 320.0, "occupancy": True},
    },
    "sensor-entry": {
        "type_key": "sensor",
        "name": "玄关传感器",
        "state": {"temperature": 29.0, "humidity": 57.0, "illuminance": 280.0, "occupancy": True},
    },
    "vacuum-1": {
        "type_key": "vacuum",
        "name": "扫地机器人",
        "state": {
            "status": "idle",
            "statusLabel": "待机",
            "battery": 100.0,
            "coverage": 0.0,
            "cleanedAreaM2": 0.0,
            "totalAreaM2": 0.0,
            "distanceM": 0.0,
            "durationS": 0.0,
            "progress": 0.0,
            "livingRoom": "客厅",
        },
    },
}


SCENES: list[dict[str, Any]] = [
    {
        "key": "home",
        "name": "回家模式",
        "icon": "home",
        "description": "开灯、拉开窗帘，空调按舒适模型自动设定",
        "priority": 50,
        "actions": [
            {"target": {"room": "玄关", "type": "light"}, "capability": "power", "value": True},
            {"target": {"room": "客厅", "type": "curtain"}, "capability": "opening", "value": 100},
            {"target": {"room": "客厅", "type": "light"}, "capability": "power", "value": True},
            {"target": {"room": "客厅", "type": "light"}, "capability": "brightness", "value": 80},
            {"target": {"room": "餐厅", "type": "light"}, "capability": "power", "value": True},
            {"target": {"room": "客厅", "type": "ac"}, "capability": "power", "value": True},
            {"target": {"room": "客厅", "type": "ac"}, "capability": "target_temp", "value": "auto"},
            {"target": {"room": "主卧", "type": "light"}, "capability": "power", "value": True},
            {"target": {"room": "厨房", "type": "light"}, "capability": "power", "value": True},
        ],
    },
    {
        "key": "away",
        "name": "离家模式",
        "icon": "logout",
        "description": "关闭全部灯光、空调和电视，合上窗帘",
        "priority": 60,
        "actions": [
            {"target": {"type": "light"}, "capability": "power", "value": False},
            {"target": {"type": "ac"}, "capability": "power", "value": False},
            {"target": {"type": "curtain"}, "capability": "opening", "value": 0},
            {"target": {"type": "tv"}, "capability": "power", "value": False},
            {"target": {"type": "dehumidifier"}, "capability": "power", "value": False},
            {"target": {"type": "socket"}, "capability": "power", "value": False},
        ],
    },
    {
        "key": "sleep",
        "name": "睡眠模式",
        "icon": "moon",
        "description": "客厅熄灯、主卧夜灯，空调低速运行",
        "priority": 55,
        "actions": [
            {"target": {"type": "light"}, "capability": "power", "value": False},
            {"target": {"room": "主卧", "type": "light"}, "capability": "power", "value": True},
            {"target": {"room": "主卧", "type": "light"}, "capability": "brightness", "value": 12},
            {"target": {"room": "主卧", "type": "light"}, "capability": "color_temp", "value": 2700},
            {"target": {"room": "客厅", "type": "ac"}, "capability": "target_temp", "value": "auto"},
            {"target": {"room": "客厅", "type": "ac"}, "capability": "fan_speed", "value": "low"},
            {"target": {"room": "主卧", "type": "ac"}, "capability": "target_temp", "value": "auto"},
            {"target": {"room": "主卧", "type": "ac"}, "capability": "fan_speed", "value": "low"},
            {"target": {"type": "curtain"}, "capability": "opening", "value": 0},
        ],
    },
    {
        "key": "movie",
        "name": "观影模式",
        "icon": "film",
        "description": "合上窗帘、调暗灯光，打开电视并维持舒适温度",
        "priority": 45,
        "actions": [
            {"target": {"room": "客厅", "type": "curtain"}, "capability": "opening", "value": 0},
            {"target": {"room": "客厅", "type": "light"}, "capability": "power", "value": True},
            {"target": {"room": "客厅", "type": "light"}, "capability": "brightness", "value": 12},
            {"target": {"room": "客厅", "type": "light"}, "capability": "color_temp", "value": 3000},
            {"target": {"room": "客厅", "type": "tv"}, "capability": "power", "value": True},
            {"target": {"room": "客厅", "type": "tv"}, "capability": "volume", "value": 25},
            {"target": {"room": "客厅", "type": "ac"}, "capability": "target_temp", "value": "auto"},
            {"target": {"room": "客厅", "type": "ac"}, "capability": "fan_speed", "value": "low"},
        ],
    },
    {
        "key": "morning",
        "name": "晨起模式",
        "icon": "sunrise",
        "description": "拉开卧室与客厅窗帘，主卧灯光渐亮",
        "priority": 52,
        "actions": [
            {"target": {"room": "主卧", "type": "curtain"}, "capability": "opening", "value": 100},
            {"target": {"room": "客厅", "type": "curtain"}, "capability": "opening", "value": 100},
            {"target": {"room": "主卧", "type": "light"}, "capability": "power", "value": True},
            {"target": {"room": "主卧", "type": "light"}, "capability": "brightness", "value": 65},
            {"target": {"room": "主卧", "type": "light"}, "capability": "color_temp", "value": 5000},
            {"target": {"room": "厨房", "type": "light"}, "capability": "power", "value": True},
            {"target": {"room": "玄关", "type": "light"}, "capability": "power", "value": True},
        ],
    },
]


AUTOMATIONS: list[dict[str, Any]] = [
    {
        "key": "evening_curtains",
        "name": "傍晚自动合帘",
        "description": "每天 19:00 合上次卧1、主卧、客厅、次卧2窗帘",
        "enabled": True,
        "mode": "single",
        "trigger": {"platform": "time", "at": "19:00:00"},
        "conditions": [],
        "actions": [
            {
                "service": "close_cover",
                "target": {
                    "entity_id": [
                        "cover.curtain_1",
                        "cover.curtain_2",
                        "cover.curtain_3",
                        "cover.curtain_4",
                    ]
                },
            }
        ],
    },
    {
        "key": "high_temp_ac",
        "name": "高温自动制冷",
        "description": "客厅温度高于 30℃ 持续 30 秒，且有人时开启空调 26℃",
        "enabled": True,
        "mode": "single",
        "trigger": {
            "platform": "numeric_state",
            "entity_id": "sensor.ac_1_current_temp",
            "above": 30,
            "for": 30,
        },
        "conditions": [
            {
                "condition": "state",
                "entity_id": "binary_sensor.sensor_1_occupancy",
                "state": "on",
            }
        ],
        "actions": [
            {"service": "turn_on", "target": {"entity_id": "climate.ac_1"}},
            {
                "service": "set_temperature",
                "target": {"entity_id": "climate.ac_1"},
                "data": {"temperature": 26},
            },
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
        "key": "hot_cooling",
        "name": "高温自动制冷",
        "enabled": False,
        "priority": 70,
        "condition": {
            "all": [
                {"sensor": "temperature", "op": "gt", "value": 30},
                {"sensor": "occupancy", "op": "eq", "value": True},
            ]
        },
        "actions": [
            {"target": {"room": "$room", "type": "ac"}, "capability": "power", "value": True},
            {"target": {"room": "$room", "type": "ac"}, "capability": "target_temp", "value": "auto"},
        ],
        "cooldown_s": 300,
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


async def _ensure_automations(session: AsyncSession) -> None:
    home = await session.scalar(select(Home).order_by(Home.id).limit(1))
    if home is None:
        return
    existing = set(
        await session.scalars(select(Automation.key).where(Automation.home_id == home.id))
    )
    for item in AUTOMATIONS:
        if item["key"] not in existing:
            session.add(Automation(home_id=home.id, **item))


async def _ensure_guest(session: AsyncSession) -> None:
    exists = await session.scalar(select(User).where(User.username == "guest").limit(1))
    if exists is None:
        session.add(
            User(
                username="guest",
                password_hash=hash_password("guest123"),
                display_name="访客",
                role="guest",
            )
        )
        await session.flush()


async def _ensure_vacuum_type(session: AsyncSession) -> None:
    """旧演示库补充扫地机器人设备类型（能力校验依赖 FurnitureType）。"""
    exists = await session.scalar(select(FurnitureType).where(FurnitureType.key == "vacuum"))
    if exists is not None:
        return
    spec = next(item for item in DEVICE_TYPES if item["key"] == "vacuum")
    session.add(FurnitureType(sort_order=len(DEVICE_TYPES), price=0, **spec))
    await session.flush()


async def _ensure_demo_rooms(session: AsyncSession, home: Home) -> dict[str, int]:
    """Make sure every room used by the current demo layout exists."""
    existing = {
        room.name: room
        for room in await session.scalars(select(Room).where(Room.home_id == home.id))
    }
    rooms: dict[str, int] = {}
    for index, name in enumerate(DEMO_ROOMS):
        room = existing.get(name)
        if room is None:
            room = Room(home_id=home.id, name=name, sort_order=index)
            session.add(room)
            await session.flush()
        else:
            room.sort_order = index
        rooms[name] = room.id
    return rooms


async def _upgrade_demo_floorplan(session: AsyncSession) -> None:
    """Upgrade an existing demo home to the 12m x 14m reference layout."""
    home = await session.scalar(select(Home).order_by(Home.id).limit(1))
    if home is None:
        return

    version_row = await session.scalar(
        select(AppSetting).where(AppSetting.key == "demo_layout_version")
    )
    current = version_row.value if version_row and isinstance(version_row.value, int) else 1
    if current >= DEMO_LAYOUT_VERSION:
        return

    rooms = await _ensure_demo_rooms(session, home)
    data = _demo_floorplan(rooms)
    floorplan = await session.scalar(select(Floorplan).where(Floorplan.home_id == home.id))
    if floorplan is None:
        session.add(Floorplan(home_id=home.id, revision=1, data=data))
    else:
        floorplan.data = data
        floorplan.revision = (floorplan.revision or 0) + 1

    home.area_m2 = 168

    type_map = {item.key: item for item in await session.scalars(select(FurnitureType))}
    rows = {
        row.object_id: row
        for row in await session.scalars(
            select(Furniture).where(Furniture.home_id == home.id)
        )
    }
    valid_ids: set[str] = set()
    for obj in data["objects"]:
        if obj.get("type") == "wall":
            continue
        object_id = obj["id"]
        valid_ids.add(object_id)
        row = rows.get(object_id)
        if row is None:
            type_key = obj.get("subType") or obj.get("type")
            type_row = type_map.get(type_key)
            session.add(
                Furniture(
                    home_id=home.id,
                    object_id=object_id,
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
            )
            continue

        row.room_id = obj.get("roomId", row.room_id)
        row.x = obj.get("x", row.x)
        row.y = obj.get("y", row.y)
        row.rotation = obj.get("rotation", row.rotation)
        row.width = obj.get("width", row.width)
        row.height = obj.get("height", row.height)
        row.depth = obj.get("depth", row.depth)
        if obj.get("name"):
            row.name = obj["name"]

    stale_ids = [row.id for object_id, row in rows.items() if object_id not in valid_ids]
    if stale_ids:
        await session.execute(
            update(Device).where(Device.furniture_id.in_(stale_ids)).values(furniture_id=None)
        )
        await session.execute(delete(Furniture).where(Furniture.id.in_(stale_ids)))
    await session.flush()

    furniture_by_object = {
        row.object_id: row
        for row in await session.scalars(
            select(Furniture).where(Furniture.home_id == home.id)
        )
    }
    devices = {
        device.object_id: device
        for device in await session.scalars(select(Device).where(Device.home_id == home.id))
    }
    for obj in data["objects"]:
        demo = DEMO_DEVICES.get(obj["id"])
        if demo is None:
            continue
        furniture = furniture_by_object.get(obj["id"])
        device = devices.get(obj["id"])
        if device is None:
            session.add(
                Device(
                    home_id=home.id,
                    room_id=obj.get("roomId"),
                    furniture_id=furniture.id if furniture else None,
                    object_id=obj["id"],
                    type_key=demo["type_key"],
                    name=demo["name"],
                    online=True,
                    state=demo["state"],
                )
            )
            continue
        device.room_id = obj.get("roomId", device.room_id)
        if furniture is not None:
            device.furniture_id = furniture.id
        device.type_key = demo["type_key"]
        device.name = demo["name"]

    stale_device_ids = [
        device.id for object_id, device in devices.items() if object_id not in valid_ids
    ]
    if stale_device_ids:
        await session.execute(delete(Device).where(Device.id.in_(stale_device_ids)))

    stale_rooms = [
        room
        for room in await session.scalars(select(Room).where(Room.home_id == home.id))
        if room.name not in DEMO_ROOMS
    ]
    if stale_rooms:
        stale_room_ids = [room.id for room in stale_rooms]
        await session.execute(
            delete(EnvSample).where(EnvSample.room_id.in_(stale_room_ids))
        )
        await session.execute(delete(Room).where(Room.id.in_(stale_room_ids)))
    await session.flush()

    scenes = {
        scene.key: scene
        for scene in await session.scalars(select(Scene).where(Scene.home_id == home.id))
    }
    for spec in SCENES:
        scene = scenes.get(spec["key"])
        if scene is None:
            session.add(Scene(home_id=home.id, **spec))
            continue
        scene.name = spec["name"]
        scene.description = spec["description"]
        scene.icon = spec["icon"]
        scene.priority = spec["priority"]
        scene.actions = spec["actions"]

    existing_env = {
        row.room_id
        for row in await session.scalars(select(EnvSample).where(EnvSample.home_id == home.id))
    }
    now = datetime.now(timezone.utc)
    for room_id in rooms.values():
        if room_id in existing_env:
            continue
        session.add(
            EnvSample(
                home_id=home.id,
                room_id=room_id,
                temperature=29.5,
                humidity=58.0,
                illuminance=320.0,
                occupancy=False,
                outdoor_temp=34.0,
                ts=now,
            )
        )

    if version_row is None:
        session.add(AppSetting(key="demo_layout_version", value=DEMO_LAYOUT_VERSION))
    else:
        version_row.value = DEMO_LAYOUT_VERSION


async def ensure_seed(session: AsyncSession) -> None:
    if await _exists(session, User):
        await _ensure_guest(session)
        await _ensure_automations(session)
        await _ensure_vacuum_type(session)
        await _upgrade_demo_floorplan(session)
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
    guest = User(
        username="guest",
        password_hash=hash_password("guest123"),
        display_name="访客",
        role="guest",
    )
    session.add_all([admin, member, guest])
    await session.flush()

    home = Home(name="演示家庭", owner_id=admin.id, area_m2=168)
    session.add(home)
    await session.flush()

    room_names = DEMO_ROOMS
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

    for automation in AUTOMATIONS:
        session.add(Automation(home_id=home.id, **automation))

    now = datetime.now(timezone.utc)
    month = now.month
    for name, room_id in rooms.items():
        session.add(
            EnvSample(
                home_id=home.id,
                room_id=room_id,
                temperature=29.5 if name == "客厅" else 29.0,
                humidity=58.0 if name == "客厅" else 56.0,
                illuminance=320.0 if name == "客厅" else 260.0,
                occupancy=name == "客厅",
                outdoor_temp=34.0,
                ts=now,
            )
        )

    settings_rows = {
        "demo_layout_version": DEMO_LAYOUT_VERSION,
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
