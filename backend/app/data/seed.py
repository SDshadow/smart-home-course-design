"""Idempotent demo seed data.

Creates one household, four rooms, smart device types + furniture templates,
a 158㎡ demo floor plan, three scenes, three automation rules and settings.
"""

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.data.models import (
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
    r = rooms
    objects: list[dict[str, Any]] = [
        # 外轮廓 15m x 10.5m，约 157.5 ㎡；左侧客厅+餐厅+厨房，右侧主卧+书房
        {"id": "w1", "type": "wall", "start": [0, 0], "end": [1500, 0], "depth": 15, "zIndex": 0},
        {"id": "w2", "type": "wall", "start": [1500, 0], "end": [1500, 1050], "depth": 15, "zIndex": 1},
        {"id": "w3", "type": "wall", "start": [1500, 1050], "end": [0, 1050], "depth": 15, "zIndex": 2},
        {"id": "w4", "type": "wall", "start": [0, 1050], "end": [0, 0], "depth": 15, "zIndex": 3},
        {"id": "w5", "type": "wall", "start": [900, 0], "end": [900, 1050], "depth": 15, "zIndex": 4},
        {"id": "w6", "type": "wall", "start": [900, 600], "end": [1500, 600], "depth": 15, "zIndex": 5},
        {"id": "w7", "type": "wall", "start": [430, 0], "end": [430, 380], "depth": 15, "zIndex": 6},
        {"id": "w8", "type": "wall", "start": [0, 380], "end": [430, 380], "depth": 15, "zIndex": 7},
        # 门窗
        {"id": "door-1", "type": "door", "subType": "door", "name": "厨房门", "x": 215, "y": 380,
         "width": 90, "height": 15, "depth": 210, "rotation": 0, "color": "#8a6a4a",
         "attachedTo": "w8", "roomId": r["厨房"], "zIndex": 8},
        {"id": "door-2", "type": "door", "subType": "door", "name": "书房门", "x": 900, "y": 820,
         "width": 90, "height": 15, "depth": 210, "rotation": 90, "color": "#8a6a4a",
         "attachedTo": "w5", "roomId": r["书房"], "zIndex": 9},
        {"id": "door-3", "type": "door", "subType": "door", "name": "主卧门", "x": 900, "y": 300,
         "width": 90, "height": 15, "depth": 210, "rotation": 90, "color": "#8a6a4a",
         "attachedTo": "w5", "roomId": r["主卧"], "zIndex": 10},
        {"id": "door-4", "type": "door", "subType": "door", "name": "入户门", "x": 560, "y": 1050,
         "width": 110, "height": 15, "depth": 210, "rotation": 0, "color": "#6b4f3a",
         "attachedTo": "w3", "roomId": r["客厅"], "zIndex": 11},
        {"id": "window-1", "type": "window", "subType": "window", "name": "客厅落地窗", "x": 760, "y": 1050,
         "width": 260, "height": 10, "depth": 150, "rotation": 0, "color": "#bae6fd",
         "roomId": r["客厅"], "zIndex": 12},
        {"id": "window-2", "type": "window", "subType": "window", "name": "主卧窗", "x": 1500, "y": 300,
         "width": 240, "height": 10, "depth": 140, "rotation": 90, "color": "#bae6fd",
         "roomId": r["主卧"], "zIndex": 13},
        {"id": "window-3", "type": "window", "subType": "window", "name": "书房窗", "x": 1200, "y": 1050,
         "width": 200, "height": 10, "depth": 140, "rotation": 0, "color": "#bae6fd",
         "roomId": r["书房"], "zIndex": 14},
        {"id": "window-4", "type": "window", "subType": "window", "name": "厨房窗", "x": 215, "y": 0,
         "width": 180, "height": 10, "depth": 130, "rotation": 0, "color": "#bae6fd",
         "roomId": r["厨房"], "zIndex": 15},
        # 客厅 + 餐厅（左侧 900 x 1050，减厨房）
        {"id": "rug-1", "type": "furniture", "subType": "floor", "name": "客厅地毯", "x": 440, "y": 700,
         "width": 560, "height": 430, "depth": 2, "rotation": 0, "color": "#d8cbb8",
         "roomId": r["客厅"], "zIndex": 16},
        {"id": "sofa-1", "type": "furniture", "subType": "sofa", "name": "布艺沙发", "x": 300, "y": 700,
         "width": 300, "height": 100, "depth": 82, "rotation": 90, "color": "#8a8178",
         "roomId": r["客厅"], "zIndex": 17},
        {"id": "coffee-1", "type": "furniture", "subType": "table", "name": "茶几", "x": 520, "y": 700,
         "width": 150, "height": 70, "depth": 45, "rotation": 0, "color": "#8a5a3c",
         "roomId": r["客厅"], "zIndex": 18},
        {"id": "tvunit-1", "type": "furniture", "subType": "tvunit", "name": "电视柜", "x": 860, "y": 700,
         "width": 240, "height": 45, "depth": 55, "rotation": 90, "color": "#3f3a35",
         "roomId": r["客厅"], "zIndex": 19},
        {"id": "tv-1", "type": "furniture", "subType": "tv", "name": "客厅电视", "x": 880, "y": 700,
         "width": 170, "height": 24, "depth": 90, "rotation": 90, "color": "#111827",
         "roomId": r["客厅"], "zIndex": 20},
        {"id": "dining-1", "type": "furniture", "subType": "table", "name": "餐桌", "x": 500, "y": 930,
         "width": 200, "height": 90, "depth": 76, "rotation": 0, "color": "#8a5a3c",
         "roomId": r["客厅"], "zIndex": 21},
        {"id": "chair-1", "type": "furniture", "subType": "chair", "name": "餐椅", "x": 500, "y": 850,
         "width": 50, "height": 50, "depth": 90, "rotation": 180, "color": "#6f7b76",
         "roomId": r["客厅"], "zIndex": 22},
        {"id": "chair-2", "type": "furniture", "subType": "chair", "name": "餐椅", "x": 500, "y": 1010,
         "width": 50, "height": 50, "depth": 90, "rotation": 0, "color": "#6f7b76",
         "roomId": r["客厅"], "zIndex": 23},
        {"id": "chair-3", "type": "furniture", "subType": "chair", "name": "餐椅", "x": 390, "y": 930,
         "width": 50, "height": 50, "depth": 90, "rotation": 90, "color": "#6f7b76",
         "roomId": r["客厅"], "zIndex": 24},
        {"id": "chair-4", "type": "furniture", "subType": "chair", "name": "餐椅", "x": 610, "y": 930,
         "width": 50, "height": 50, "depth": 90, "rotation": 270, "color": "#6f7b76",
         "roomId": r["客厅"], "zIndex": 25},
        {"id": "ac-1", "type": "furniture", "subType": "ac", "name": "客厅空调", "x": 760, "y": 35,
         "width": 100, "height": 28, "depth": 22, "rotation": 0, "color": "#e2e8f0",
         "roomId": r["客厅"], "zIndex": 26},
        {"id": "light-1", "type": "furniture", "subType": "light", "name": "客厅主灯", "x": 480, "y": 640,
         "width": 60, "height": 60, "depth": 18, "rotation": 0, "color": "#fde68a",
         "roomId": r["客厅"], "zIndex": 27},
        {"id": "curtain-1", "type": "furniture", "subType": "curtain", "name": "客厅窗帘", "x": 760, "y": 1035,
         "width": 260, "height": 10, "depth": 220, "rotation": 0, "color": "#d9c9b5",
         "attachedTo": "w3", "roomId": r["客厅"], "zIndex": 28},
        {"id": "dehumidifier-1", "type": "furniture", "subType": "dehumidifier", "name": "客厅除湿机",
         "x": 70, "y": 700, "width": 45, "height": 45, "depth": 70, "rotation": 0, "color": "#cbd5e1",
         "roomId": r["客厅"], "zIndex": 29},
        {"id": "plant-1", "type": "furniture", "subType": "planter", "name": "客厅绿植", "x": 70, "y": 980,
         "width": 60, "height": 60, "depth": 80, "rotation": 0, "color": "#4d6b3a",
         "roomId": r["客厅"], "zIndex": 30},
        {"id": "socket-1", "type": "furniture", "subType": "socket", "name": "电视柜插座", "x": 845, "y": 600,
         "width": 10, "height": 10, "depth": 5, "rotation": 0, "color": "#f8fafc",
         "roomId": r["客厅"], "zIndex": 31},
        {"id": "sensor-1", "type": "furniture", "subType": "sensor", "name": "客厅环境传感器", "x": 845, "y": 720,
         "width": 12, "height": 12, "depth": 5, "rotation": 0, "color": "#a7f3d0",
         "roomId": r["客厅"], "zIndex": 32},
        # 主卧（右侧 600 x 600）
        {"id": "rug-2", "type": "furniture", "subType": "floor", "name": "主卧地毯", "x": 1200, "y": 380,
         "width": 320, "height": 240, "depth": 2, "rotation": 0, "color": "#e6dac8",
         "roomId": r["主卧"], "zIndex": 33},
        {"id": "bed-1", "type": "furniture", "subType": "bed", "name": "主卧双人床", "x": 1230, "y": 280,
         "width": 220, "height": 220, "depth": 55, "rotation": 0, "color": "#5a4a3a",
         "roomId": r["主卧"], "zIndex": 34},
        {"id": "side-1", "type": "furniture", "subType": "table", "name": "主卧床头柜", "x": 1060, "y": 220,
         "width": 50, "height": 45, "depth": 45, "rotation": 0, "color": "#7a5a3e",
         "roomId": r["主卧"], "zIndex": 35},
        {"id": "wardrobe-1", "type": "furniture", "subType": "wardrobe", "name": "主卧衣柜", "x": 1020, "y": 80,
         "width": 240, "height": 60, "depth": 200, "rotation": 0, "color": "#8a7a68",
         "roomId": r["主卧"], "zIndex": 36},
        {"id": "ac-2", "type": "furniture", "subType": "ac", "name": "主卧空调", "x": 1250, "y": 35,
         "width": 100, "height": 28, "depth": 22, "rotation": 0, "color": "#e2e8f0",
         "roomId": r["主卧"], "zIndex": 37},
        {"id": "light-2", "type": "furniture", "subType": "light", "name": "主卧主灯", "x": 1200, "y": 330,
         "width": 55, "height": 55, "depth": 18, "rotation": 0, "color": "#fde68a",
         "roomId": r["主卧"], "zIndex": 38},
        {"id": "curtain-2", "type": "furniture", "subType": "curtain", "name": "主卧窗帘", "x": 1483, "y": 300,
         "width": 240, "height": 10, "depth": 220, "rotation": 90, "color": "#d9c9b5",
         "attachedTo": "w2", "roomId": r["主卧"], "zIndex": 39},
        # 书房（右侧 600 x 450）
        {"id": "desk-1", "type": "furniture", "subType": "desk", "name": "书桌", "x": 1200, "y": 900,
         "width": 190, "height": 80, "depth": 76, "rotation": 0, "color": "#7a5a3e",
         "roomId": r["书房"], "zIndex": 40},
        {"id": "chair-5", "type": "furniture", "subType": "chair", "name": "书椅", "x": 1200, "y": 800,
         "width": 50, "height": 50, "depth": 90, "rotation": 0, "color": "#6f7b76",
         "roomId": r["书房"], "zIndex": 41},
        {"id": "bookshelf-1", "type": "furniture", "subType": "bookshelf", "name": "书架", "x": 960, "y": 830,
         "width": 200, "height": 60, "depth": 180, "rotation": 90, "color": "#6b4f3a",
         "roomId": r["书房"], "zIndex": 42},
        {"id": "light-3", "type": "furniture", "subType": "light", "name": "书房主灯", "x": 1200, "y": 750,
         "width": 50, "height": 50, "depth": 18, "rotation": 0, "color": "#fde68a",
         "roomId": r["书房"], "zIndex": 43},
        {"id": "curtain-3", "type": "furniture", "subType": "curtain", "name": "书房窗帘", "x": 1200, "y": 1035,
         "width": 200, "height": 10, "depth": 220, "rotation": 0, "color": "#d9c9b5",
         "attachedTo": "w3", "roomId": r["书房"], "zIndex": 44},
        # 厨房（左上 430 x 380）
        {"id": "counter-1", "type": "furniture", "subType": "counter", "name": "厨房台面", "x": 215, "y": 70,
         "width": 360, "height": 60, "depth": 90, "rotation": 0, "color": "#57534e",
         "roomId": r["厨房"], "zIndex": 45},
        {"id": "stove-1", "type": "furniture", "subType": "stove", "name": "灶台", "x": 150, "y": 155,
         "width": 70, "height": 70, "depth": 90, "rotation": 0, "color": "#2b2f36",
         "roomId": r["厨房"], "zIndex": 46},
        {"id": "sink-1", "type": "furniture", "subType": "sink", "name": "水槽", "x": 300, "y": 155,
         "width": 70, "height": 55, "depth": 85, "rotation": 0, "color": "#9ca3af",
         "roomId": r["厨房"], "zIndex": 47},
        {"id": "fridge-1", "type": "furniture", "subType": "fridge", "name": "冰箱", "x": 380, "y": 280,
         "width": 75, "height": 75, "depth": 160, "rotation": 0, "color": "#d7d9dc",
         "roomId": r["厨房"], "zIndex": 48},
        {"id": "light-4", "type": "furniture", "subType": "light", "name": "厨房主灯", "x": 215, "y": 230,
         "width": 50, "height": 50, "depth": 18, "rotation": 0, "color": "#fde68a",
         "roomId": r["厨房"], "zIndex": 49},
        # 主卧套内卫生间（卫浴家具，保证 category=bathroom 有真实数据）
        {"id": "bathtub-1", "type": "furniture", "subType": "bathtub", "name": "主卫浴缸", "x": 995, "y": 520,
         "width": 170, "height": 75, "depth": 60, "rotation": 0, "color": "#e0f2fe",
         "roomId": r["主卧"], "zIndex": 50},
        {"id": "shower-1", "type": "furniture", "subType": "shower", "name": "主卫淋浴", "x": 1180, "y": 540,
         "width": 90, "height": 90, "depth": 210, "rotation": 0, "color": "#bae6fd",
         "roomId": r["主卧"], "zIndex": 51},
        {"id": "toilet-1", "type": "furniture", "subType": "toilet", "name": "主卫马桶", "x": 1400, "y": 520,
         "width": 40, "height": 65, "depth": 40, "rotation": 0, "color": "#f3f4f6",
         "roomId": r["主卧"], "zIndex": 52},
        {"id": "basin-1", "type": "furniture", "subType": "basin", "name": "主卫洗手台", "x": 950, "y": 430,
         "width": 55, "height": 45, "depth": 85, "rotation": 0, "color": "#dbeafe",
         "roomId": r["主卧"], "zIndex": 53},
    ]
    return {"version": 1, "objects": objects}

DEMO_DEVICES: dict[str, dict[str, Any]] = {
    "ac-1": {
        "type_key": "ac",
        "name": "客厅空调",
        "state": {"power": False, "mode": "cool", "target_temp": 26, "fan_speed": "auto",
                  "current_temp": 29.5, "indoor_humidity": 58.0, "status": "off"},
    },
    "light-1": {
        "type_key": "light",
        "name": "客厅主灯",
        "state": {"power": False, "brightness": 80, "color_temp": 4000, "status": "off"},
    },
    "curtain-1": {
        "type_key": "curtain",
        "name": "客厅窗帘",
        "state": {"opening": 0, "power": False, "status": "closed"},
    },
    "dehumidifier-1": {
        "type_key": "dehumidifier",
        "name": "客厅除湿机",
        "state": {"power": False, "target_humidity": 55, "current_humidity": 58.0,
                  "fan_speed": "auto", "status": "off"},
    },
    "tv-1": {
        "type_key": "tv",
        "name": "客厅电视",
        "state": {"power": False, "volume": 25, "input": "hdmi1", "status": "off"},
    },
    "socket-1": {
        "type_key": "socket",
        "name": "电视柜插座",
        "state": {"power": False, "power_w": 0, "status": "off"},
    },
    "sensor-1": {
        "type_key": "sensor",
        "name": "客厅环境传感器",
        "state": {"temperature": 29.5, "humidity": 58.0, "illuminance": 320.0, "occupancy": True},
    },
    "ac-2": {
        "type_key": "ac",
        "name": "主卧空调",
        "state": {"power": False, "mode": "cool", "target_temp": 26, "fan_speed": "auto",
                  "current_temp": 29.0, "indoor_humidity": 56.0, "status": "off"},
    },
    "light-2": {
        "type_key": "light",
        "name": "主卧主灯",
        "state": {"power": False, "brightness": 60, "color_temp": 4000, "status": "off"},
    },
    "curtain-2": {
        "type_key": "curtain",
        "name": "主卧窗帘",
        "state": {"opening": 0, "power": False, "status": "closed"},
    },
    "light-3": {
        "type_key": "light",
        "name": "书房主灯",
        "state": {"power": False, "brightness": 70, "color_temp": 4000, "status": "off"},
    },
    "curtain-3": {
        "type_key": "curtain",
        "name": "书房窗帘",
        "state": {"opening": 0, "power": False, "status": "closed"},
    },
    "light-4": {
        "type_key": "light",
        "name": "厨房主灯",
        "state": {"power": False, "brightness": 80, "color_temp": 4500, "status": "off"},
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
            {"target": {"room": "客厅", "type": "curtain"}, "capability": "opening", "value": 100},
            {"target": {"room": "客厅", "type": "light"}, "capability": "power", "value": True},
            {"target": {"room": "客厅", "type": "light"}, "capability": "brightness", "value": 80},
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
            {"target": {"room": "客厅", "type": "light"}, "capability": "power", "value": False},
            {"target": {"room": "书房", "type": "light"}, "capability": "power", "value": False},
            {"target": {"room": "厨房", "type": "light"}, "capability": "power", "value": False},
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
        ],
    },
]


AUTOMATIONS: list[dict[str, Any]] = [
    {
        "key": "evening_curtains",
        "name": "傍晚自动合帘",
        "description": "每天 19:00 合上客厅、主卧、书房窗帘",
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


async def _upgrade_demo_floorplan(session: AsyncSession) -> None:
    """Replace the old 8m x 6m demo with the 15m x 10.5m layout once."""
    home = await session.scalar(select(Home).order_by(Home.id).limit(1))
    if home is None or (home.area_m2 or 0) >= 150:
        return

    rooms = {
        room.name: room.id
        for room in await session.scalars(select(Room).where(Room.home_id == home.id))
    }
    if not {"客厅", "主卧", "书房", "厨房"}.issubset(rooms):
        return

    data = _demo_floorplan(rooms)
    floorplan = await session.scalar(select(Floorplan).where(Floorplan.home_id == home.id))
    if floorplan is None:
        session.add(Floorplan(home_id=home.id, revision=1, data=data))
    else:
        floorplan.data = data
        floorplan.revision = (floorplan.revision or 0) + 1

    home.area_m2 = 158

    type_map = {item.key: item for item in await session.scalars(select(FurnitureType))}
    rows = {
        row.object_id: row
        for row in await session.scalars(
            select(Furniture).where(Furniture.home_id == home.id)
        )
    }
    for obj in data["objects"]:
        if obj.get("type") == "wall":
            continue
        row = rows.get(obj["id"])
        if row is None:
            type_key = obj.get("subType") or obj.get("type")
            type_row = type_map.get(type_key)
            session.add(
                Furniture(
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


async def ensure_seed(session: AsyncSession) -> None:
    if await _exists(session, User):
        await _ensure_guest(session)
        await _ensure_automations(session)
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

    home = Home(name="演示家庭", owner_id=admin.id, area_m2=158)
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
