"""Idempotent demo seed data.

Creates one household, fourteen areas, smart device types + furniture
templates, a 176㎡ four-bedroom demo floor plan (LDK, master suite, two
secondary bedrooms, study, two bathrooms, balcony, hallway and storage),
five scenes, automation rules and settings.
"""

from datetime import datetime, timezone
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


DEMO_ROOMS: list[str] = [
    "玄关",
    "客厅",
    "餐厅",
    "厨房",
    "书房",
    "储物间",
    "阳台",
    "主卧",
    "衣帽间",
    "主卫",
    "次卧1",
    "次卧2",
    "公卫",
    "走廊",
]

DEMO_LAYOUT_VERSION = 3

def _demo_floorplan(rooms: dict[str, int]) -> dict[str, Any]:
    r = rooms
    objects: list[dict[str, Any]] = [
        # 外轮廓 16m x 11m，约 176 ㎡：左侧 LDK + 厨房 + 书房 + 储物 + 玄关 + 阳台，
        # 右侧主卧套房（主卧 + 衣帽间 + 主卫）+ 两次卧 + 公卫 + 走廊。
        {"id": "w1", "type": "wall", "start": [0, 0], "end": [1600, 0], "depth": 15, "zIndex": 0},
        {"id": "w2", "type": "wall", "start": [1600, 0], "end": [1600, 1100], "depth": 15, "zIndex": 1},
        {"id": "w3", "type": "wall", "start": [1600, 1100], "end": [0, 1100], "depth": 15, "zIndex": 2},
        {"id": "w4", "type": "wall", "start": [0, 1100], "end": [0, 0], "depth": 15, "zIndex": 3},
        {"id": "w5", "type": "wall", "start": [950, 0], "end": [950, 1100], "depth": 15, "zIndex": 4},
        {"id": "w6", "type": "wall", "start": [0, 320], "end": [950, 320], "depth": 15, "zIndex": 5},
        {"id": "w7", "type": "wall", "start": [380, 0], "end": [380, 320], "depth": 15, "zIndex": 6},
        {"id": "w8", "type": "wall", "start": [760, 0], "end": [760, 320], "depth": 15, "zIndex": 7},
        {"id": "w9", "type": "wall", "start": [0, 1000], "end": [950, 1000], "depth": 15, "zIndex": 8},
        {"id": "w10", "type": "wall", "start": [250, 850], "end": [250, 1000], "depth": 15, "zIndex": 9},
        {"id": "w11", "type": "wall", "start": [950, 500], "end": [1600, 500], "depth": 15, "zIndex": 10},
        {"id": "w12", "type": "wall", "start": [1350, 0], "end": [1350, 230], "depth": 15, "zIndex": 11},
        {"id": "w13", "type": "wall", "start": [1350, 230], "end": [1600, 230], "depth": 15, "zIndex": 12},
        {"id": "w14", "type": "wall", "start": [1350, 230], "end": [1350, 500], "depth": 15, "zIndex": 13},
        {"id": "w15", "type": "wall", "start": [1200, 500], "end": [1200, 800], "depth": 15, "zIndex": 14},
        {"id": "w16", "type": "wall", "start": [950, 800], "end": [1600, 800], "depth": 15, "zIndex": 15},
        {"id": "w17", "type": "wall", "start": [1130, 800], "end": [1130, 1100], "depth": 15, "zIndex": 16},

        # 门
        {"id": "door-1", "type": "door", "subType": "door", "name": "厨房门", "x": 190, "y": 320,
         "width": 90, "height": 15, "depth": 210, "rotation": 0, "color": "#3a3a3a",
         "attachedTo": "w6", "roomId": r["厨房"], "zIndex": 17},
        {"id": "door-2", "type": "door", "subType": "door", "name": "书房门", "x": 570, "y": 320,
         "width": 90, "height": 15, "depth": 210, "rotation": 0, "color": "#3a3a3a",
         "attachedTo": "w6", "roomId": r["书房"], "zIndex": 18},
        {"id": "door-3", "type": "door", "subType": "door", "name": "储物间门", "x": 855, "y": 320,
         "width": 80, "height": 15, "depth": 210, "rotation": 0, "color": "#3a3a3a",
         "attachedTo": "w6", "roomId": r["储物间"], "zIndex": 19},
        {"id": "door-4", "type": "door", "subType": "door", "name": "入户门", "x": 0, "y": 930,
         "width": 110, "height": 15, "depth": 210, "rotation": 90, "color": "#1f1f1f",
         "attachedTo": "w4", "roomId": r["玄关"], "zIndex": 20},
        {"id": "door-5", "type": "door", "subType": "door", "name": "主卧门", "x": 950, "y": 350,
         "width": 90, "height": 15, "depth": 210, "rotation": 90, "color": "#3a3a3a",
         "attachedTo": "w5", "roomId": r["主卧"], "zIndex": 21},
        {"id": "door-6", "type": "door", "subType": "door", "name": "衣帽间门", "x": 1350, "y": 120,
         "width": 80, "height": 15, "depth": 210, "rotation": 90, "color": "#3a3a3a",
         "attachedTo": "w12", "roomId": r["衣帽间"], "zIndex": 22},
        {"id": "door-7", "type": "door", "subType": "door", "name": "主卫门", "x": 1475, "y": 230,
         "width": 80, "height": 15, "depth": 210, "rotation": 0, "color": "#3a3a3a",
         "attachedTo": "w13", "roomId": r["主卫"], "zIndex": 23},
        {"id": "door-8", "type": "door", "subType": "door", "name": "次卧1门", "x": 1200, "y": 650,
         "width": 85, "height": 15, "depth": 210, "rotation": 90, "color": "#3a3a3a",
         "attachedTo": "w15", "roomId": r["次卧1"], "zIndex": 24},
        {"id": "door-9", "type": "door", "subType": "door", "name": "次卧2门", "x": 1165, "y": 800,
         "width": 70, "height": 15, "depth": 210, "rotation": 0, "color": "#3a3a3a",
         "attachedTo": "w16", "roomId": r["次卧2"], "zIndex": 25},
        {"id": "door-10", "type": "door", "subType": "door", "name": "公卫门", "x": 1030, "y": 800,
         "width": 80, "height": 15, "depth": 210, "rotation": 0, "color": "#3a3a3a",
         "attachedTo": "w16", "roomId": r["公卫"], "zIndex": 26},
        {"id": "door-11", "type": "door", "subType": "door", "name": "阳台推拉门", "x": 480, "y": 1000,
         "width": 260, "height": 15, "depth": 210, "rotation": 0, "color": "#1f1f1f",
         "attachedTo": "w9", "roomId": r["阳台"], "zIndex": 27},
        {"id": "door-12", "type": "door", "subType": "door", "name": "走廊门", "x": 950, "y": 650,
         "width": 90, "height": 15, "depth": 210, "rotation": 90, "color": "#3a3a3a",
         "attachedTo": "w5", "roomId": r["走廊"], "zIndex": 28},

        # 窗
        {"id": "window-1", "type": "window", "subType": "window", "name": "厨房窗", "x": 190, "y": 0,
         "width": 180, "height": 10, "depth": 130, "rotation": 0, "color": "#e5e5e5",
         "roomId": r["厨房"], "zIndex": 29},
        {"id": "window-2", "type": "window", "subType": "window", "name": "书房窗", "x": 570, "y": 0,
         "width": 180, "height": 10, "depth": 130, "rotation": 0, "color": "#e5e5e5",
         "roomId": r["书房"], "zIndex": 30},
        {"id": "window-3", "type": "window", "subType": "window", "name": "主卧窗", "x": 1150, "y": 0,
         "width": 220, "height": 10, "depth": 140, "rotation": 0, "color": "#e5e5e5",
         "roomId": r["主卧"], "zIndex": 31},
        {"id": "window-4", "type": "window", "subType": "window", "name": "阳台窗", "x": 480, "y": 1100,
         "width": 260, "height": 10, "depth": 140, "rotation": 0, "color": "#e5e5e5",
         "roomId": r["阳台"], "zIndex": 32},
        {"id": "window-5", "type": "window", "subType": "window", "name": "次卧1窗", "x": 1600, "y": 650,
         "width": 160, "height": 10, "depth": 140, "rotation": 90, "color": "#e5e5e5",
         "roomId": r["次卧1"], "zIndex": 33},
        {"id": "window-6", "type": "window", "subType": "window", "name": "次卧2窗", "x": 1600, "y": 950,
         "width": 160, "height": 10, "depth": 140, "rotation": 90, "color": "#e5e5e5",
         "roomId": r["次卧2"], "zIndex": 34},
        {"id": "window-7", "type": "window", "subType": "window", "name": "公卫窗", "x": 1040, "y": 1100,
         "width": 100, "height": 10, "depth": 110, "rotation": 0, "color": "#e5e5e5",
         "roomId": r["公卫"], "zIndex": 35},
        {"id": "window-8", "type": "window", "subType": "window", "name": "主卫窗", "x": 1600, "y": 360,
         "width": 100, "height": 10, "depth": 110, "rotation": 90, "color": "#e5e5e5",
         "roomId": r["主卫"], "zIndex": 36},
        {"id": "window-9", "type": "window", "subType": "window", "name": "衣帽间窗", "x": 1600, "y": 120,
         "width": 100, "height": 10, "depth": 110, "rotation": 90, "color": "#e5e5e5",
         "roomId": r["衣帽间"], "zIndex": 37},

        # 玄关
        {"id": "entry-shoe", "type": "furniture", "subType": "tvunit", "name": "玄关鞋柜", "x": 120, "y": 930,
         "width": 170, "height": 40, "depth": 90, "rotation": 0, "color": "#3a3a3a",
         "roomId": r["玄关"], "zIndex": 38},
        {"id": "entry-rug", "type": "furniture", "subType": "floor", "name": "玄关地毯", "x": 130, "y": 930,
         "width": 160, "height": 110, "depth": 2, "rotation": 0, "color": "#bdbdbd",
         "roomId": r["玄关"], "zIndex": 39},
        {"id": "entry-plant", "type": "furniture", "subType": "planter", "name": "玄关绿植", "x": 205, "y": 880,
         "width": 40, "height": 40, "depth": 70, "rotation": 0, "color": "#4d5a4d",
         "roomId": r["玄关"], "zIndex": 40},
        {"id": "light-entry", "type": "furniture", "subType": "light", "name": "玄关灯", "x": 120, "y": 900,
         "width": 40, "height": 40, "depth": 18, "rotation": 0, "color": "#f5f5f5",
         "roomId": r["玄关"], "zIndex": 41},

        # 客厅
        {"id": "rug-1", "type": "furniture", "subType": "floor", "name": "客厅地毯", "x": 580, "y": 480,
         "width": 480, "height": 320, "depth": 2, "rotation": 0, "color": "#bdbdbd",
         "roomId": r["客厅"], "zIndex": 42},
        {"id": "sofa-1", "type": "furniture", "subType": "sofa", "name": "布艺沙发", "x": 330, "y": 480,
         "width": 260, "height": 90, "depth": 82, "rotation": 270, "color": "#8a8a8a",
         "roomId": r["客厅"], "zIndex": 43},
        {"id": "coffee-1", "type": "furniture", "subType": "table", "name": "茶几", "x": 620, "y": 480,
         "width": 140, "height": 70, "depth": 45, "rotation": 0, "color": "#2a2a2a",
         "roomId": r["客厅"], "zIndex": 44},
        {"id": "tvunit-1", "type": "furniture", "subType": "tvunit", "name": "电视柜", "x": 915, "y": 480,
         "width": 200, "height": 40, "depth": 55, "rotation": 90, "color": "#2a2a2a",
         "roomId": r["客厅"], "zIndex": 45},
        {"id": "tv-1", "type": "furniture", "subType": "tv", "name": "客厅电视", "x": 920, "y": 480,
         "width": 150, "height": 24, "depth": 90, "rotation": 90, "color": "#0f0f0f",
         "roomId": r["客厅"], "zIndex": 46},
        {"id": "chair-6", "type": "furniture", "subType": "chair", "name": "单人椅", "x": 330, "y": 640,
         "width": 60, "height": 60, "depth": 85, "rotation": 315, "color": "#737373",
         "roomId": r["客厅"], "zIndex": 47},
        {"id": "ac-1", "type": "furniture", "subType": "ac", "name": "客厅空调", "x": 600, "y": 345,
         "width": 100, "height": 28, "depth": 22, "rotation": 0, "color": "#e5e5e5",
         "roomId": r["客厅"], "zIndex": 48},
        {"id": "light-1", "type": "furniture", "subType": "light", "name": "客厅主灯", "x": 580, "y": 400,
         "width": 60, "height": 60, "depth": 18, "rotation": 0, "color": "#f5f5f5",
         "roomId": r["客厅"], "zIndex": 49},
        {"id": "curtain-1", "type": "furniture", "subType": "curtain", "name": "客厅窗帘", "x": 480, "y": 1085,
         "width": 260, "height": 10, "depth": 220, "rotation": 0, "color": "#d4d4d4",
         "attachedTo": "w3", "roomId": r["客厅"], "zIndex": 50},
        {"id": "dehumidifier-1", "type": "furniture", "subType": "dehumidifier", "name": "客厅除湿机",
         "x": 285, "y": 780, "width": 45, "height": 45, "depth": 70, "rotation": 0, "color": "#a3a3a3",
         "roomId": r["客厅"], "zIndex": 51},
        {"id": "plant-1", "type": "furniture", "subType": "planter", "name": "客厅绿植", "x": 290, "y": 350,
         "width": 50, "height": 50, "depth": 70, "rotation": 0, "color": "#4d5a4d",
         "roomId": r["客厅"], "zIndex": 52},
        {"id": "socket-1", "type": "furniture", "subType": "socket", "name": "电视柜插座", "x": 900, "y": 600,
         "width": 10, "height": 10, "depth": 5, "rotation": 0, "color": "#fafafa",
         "roomId": r["客厅"], "zIndex": 53},
        {"id": "sensor-1", "type": "furniture", "subType": "sensor", "name": "客厅环境传感器", "x": 800, "y": 700,
         "width": 12, "height": 12, "depth": 5, "rotation": 0, "color": "#d4d4d4",
         "roomId": r["客厅"], "zIndex": 54},

        # 餐厅（LDK 一体）
        {"id": "rug-dining", "type": "furniture", "subType": "floor", "name": "餐厅地毯", "x": 600, "y": 800,
         "width": 380, "height": 240, "depth": 2, "rotation": 0, "color": "#c4c4c4",
         "roomId": r["餐厅"], "zIndex": 55},
        {"id": "dining-1", "type": "furniture", "subType": "table", "name": "餐桌", "x": 600, "y": 800,
         "width": 220, "height": 100, "depth": 76, "rotation": 0, "color": "#3a3a3a",
         "roomId": r["餐厅"], "zIndex": 56},
        {"id": "chair-1", "type": "furniture", "subType": "chair", "name": "餐椅", "x": 600, "y": 720,
         "width": 50, "height": 50, "depth": 90, "rotation": 180, "color": "#737373",
         "roomId": r["餐厅"], "zIndex": 57},
        {"id": "chair-2", "type": "furniture", "subType": "chair", "name": "餐椅", "x": 600, "y": 880,
         "width": 50, "height": 50, "depth": 90, "rotation": 0, "color": "#737373",
         "roomId": r["餐厅"], "zIndex": 58},
        {"id": "chair-3", "type": "furniture", "subType": "chair", "name": "餐椅", "x": 490, "y": 800,
         "width": 50, "height": 50, "depth": 90, "rotation": 90, "color": "#737373",
         "roomId": r["餐厅"], "zIndex": 59},
        {"id": "chair-4", "type": "furniture", "subType": "chair", "name": "餐椅", "x": 710, "y": 800,
         "width": 50, "height": 50, "depth": 90, "rotation": 270, "color": "#737373",
         "roomId": r["餐厅"], "zIndex": 60},
        {"id": "sideboard-1", "type": "furniture", "subType": "tvunit", "name": "餐边柜", "x": 915, "y": 820,
         "width": 180, "height": 40, "depth": 55, "rotation": 90, "color": "#2a2a2a",
         "roomId": r["餐厅"], "zIndex": 61},
        {"id": "light-dining", "type": "furniture", "subType": "light", "name": "餐厅吊灯", "x": 600, "y": 800,
         "width": 55, "height": 55, "depth": 18, "rotation": 0, "color": "#f5f5f5",
         "roomId": r["餐厅"], "zIndex": 62},

        # 厨房
        {"id": "counter-1", "type": "furniture", "subType": "counter", "name": "厨房台面", "x": 190, "y": 60,
         "width": 340, "height": 60, "depth": 90, "rotation": 0, "color": "#3a3a3a",
         "roomId": r["厨房"], "zIndex": 63},
        {"id": "stove-1", "type": "furniture", "subType": "stove", "name": "灶台", "x": 110, "y": 150,
         "width": 70, "height": 70, "depth": 90, "rotation": 0, "color": "#1c1c1c",
         "roomId": r["厨房"], "zIndex": 64},
        {"id": "sink-1", "type": "furniture", "subType": "sink", "name": "水槽", "x": 270, "y": 150,
         "width": 70, "height": 55, "depth": 85, "rotation": 0, "color": "#a3a3a3",
         "roomId": r["厨房"], "zIndex": 65},
        {"id": "fridge-1", "type": "furniture", "subType": "fridge", "name": "冰箱", "x": 330, "y": 260,
         "width": 70, "height": 70, "depth": 150, "rotation": 0, "color": "#d4d4d4",
         "roomId": r["厨房"], "zIndex": 66},
        {"id": "light-4", "type": "furniture", "subType": "light", "name": "厨房主灯", "x": 190, "y": 210,
         "width": 50, "height": 50, "depth": 18, "rotation": 0, "color": "#f5f5f5",
         "roomId": r["厨房"], "zIndex": 67},
        {"id": "socket-kitchen", "type": "furniture", "subType": "socket", "name": "厨房插座", "x": 350, "y": 110,
         "width": 10, "height": 10, "depth": 5, "rotation": 0, "color": "#fafafa",
         "roomId": r["厨房"], "zIndex": 68},

        # 书房 / 客房
        {"id": "desk-1", "type": "furniture", "subType": "desk", "name": "书桌", "x": 570, "y": 100,
         "width": 180, "height": 70, "depth": 76, "rotation": 0, "color": "#3a3a3a",
         "roomId": r["书房"], "zIndex": 69},
        {"id": "chair-5", "type": "furniture", "subType": "chair", "name": "书椅", "x": 570, "y": 200,
         "width": 50, "height": 50, "depth": 90, "rotation": 180, "color": "#737373",
         "roomId": r["书房"], "zIndex": 70},
        {"id": "bookshelf-1", "type": "furniture", "subType": "bookshelf", "name": "书架", "x": 410, "y": 170,
         "width": 50, "height": 160, "depth": 180, "rotation": 90, "color": "#2a2a2a",
         "roomId": r["书房"], "zIndex": 71},
        {"id": "light-3", "type": "furniture", "subType": "light", "name": "书房主灯", "x": 570, "y": 170,
         "width": 50, "height": 50, "depth": 18, "rotation": 0, "color": "#f5f5f5",
         "roomId": r["书房"], "zIndex": 72},
        {"id": "curtain-3", "type": "furniture", "subType": "curtain", "name": "书房窗帘", "x": 570, "y": 15,
         "width": 180, "height": 10, "depth": 220, "rotation": 0, "color": "#d4d4d4",
         "attachedTo": "w1", "roomId": r["书房"], "zIndex": 73},
        {"id": "socket-study", "type": "furniture", "subType": "socket", "name": "书房插座", "x": 700, "y": 60,
         "width": 10, "height": 10, "depth": 5, "rotation": 0, "color": "#fafafa",
         "roomId": r["书房"], "zIndex": 74},

        # 储物间 / 家政区
        {"id": "store-shelf", "type": "furniture", "subType": "bookshelf", "name": "储物架", "x": 790, "y": 160,
         "width": 50, "height": 220, "depth": 180, "rotation": 90, "color": "#2a2a2a",
         "roomId": r["储物间"], "zIndex": 75},
        {"id": "store-cabinet", "type": "furniture", "subType": "wardrobe", "name": "储物柜", "x": 900, "y": 80,
         "width": 80, "height": 60, "depth": 160, "rotation": 0, "color": "#3a3a3a",
         "roomId": r["储物间"], "zIndex": 76},
        {"id": "light-store", "type": "furniture", "subType": "light", "name": "储物间灯", "x": 850, "y": 160,
         "width": 40, "height": 40, "depth": 18, "rotation": 0, "color": "#f5f5f5",
         "roomId": r["储物间"], "zIndex": 77},
        {"id": "socket-store", "type": "furniture", "subType": "socket", "name": "储物间插座", "x": 920, "y": 250,
         "width": 10, "height": 10, "depth": 5, "rotation": 0, "color": "#fafafa",
         "roomId": r["储物间"], "zIndex": 78},

        # 阳台
        {"id": "balcony-cabinet", "type": "furniture", "subType": "tvunit", "name": "阳台柜", "x": 120, "y": 1050,
         "width": 180, "height": 40, "depth": 50, "rotation": 0, "color": "#3a3a3a",
         "roomId": r["阳台"], "zIndex": 79},
        {"id": "balcony-chair", "type": "furniture", "subType": "chair", "name": "阳台椅", "x": 400, "y": 1050,
         "width": 55, "height": 55, "depth": 80, "rotation": 0, "color": "#737373",
         "roomId": r["阳台"], "zIndex": 80},
        {"id": "balcony-plant", "type": "furniture", "subType": "planter", "name": "阳台绿植", "x": 850, "y": 1050,
         "width": 50, "height": 50, "depth": 70, "rotation": 0, "color": "#4d5a4d",
         "roomId": r["阳台"], "zIndex": 81},
        {"id": "light-balcony", "type": "furniture", "subType": "light", "name": "阳台灯", "x": 500, "y": 1050,
         "width": 45, "height": 45, "depth": 18, "rotation": 0, "color": "#f5f5f5",
         "roomId": r["阳台"], "zIndex": 82},
        {"id": "sensor-balcony", "type": "furniture", "subType": "sensor", "name": "阳台传感器", "x": 800, "y": 1030,
         "width": 12, "height": 12, "depth": 5, "rotation": 0, "color": "#d4d4d4",
         "roomId": r["阳台"], "zIndex": 83},

        # 主卧
        {"id": "rug-2", "type": "furniture", "subType": "floor", "name": "主卧地毯", "x": 1150, "y": 360,
         "width": 300, "height": 240, "depth": 2, "rotation": 0, "color": "#c4c4c4",
         "roomId": r["主卧"], "zIndex": 84},
        {"id": "bed-1", "type": "furniture", "subType": "bed", "name": "主卧双人床", "x": 1150, "y": 260,
         "width": 200, "height": 210, "depth": 55, "rotation": 0, "color": "#3a3a3a",
         "roomId": r["主卧"], "zIndex": 85},
        {"id": "side-1", "type": "furniture", "subType": "table", "name": "主卧床头柜", "x": 1000, "y": 200,
         "width": 50, "height": 45, "depth": 45, "rotation": 0, "color": "#2a2a2a",
         "roomId": r["主卧"], "zIndex": 86},
        {"id": "side-2", "type": "furniture", "subType": "table", "name": "主卧床头柜", "x": 1300, "y": 200,
         "width": 50, "height": 45, "depth": 45, "rotation": 0, "color": "#2a2a2a",
         "roomId": r["主卧"], "zIndex": 87},
        {"id": "ac-2", "type": "furniture", "subType": "ac", "name": "主卧空调", "x": 1200, "y": 35,
         "width": 100, "height": 28, "depth": 22, "rotation": 0, "color": "#e5e5e5",
         "roomId": r["主卧"], "zIndex": 88},
        {"id": "light-2", "type": "furniture", "subType": "light", "name": "主卧主灯", "x": 1150, "y": 440,
         "width": 55, "height": 55, "depth": 18, "rotation": 0, "color": "#f5f5f5",
         "roomId": r["主卧"], "zIndex": 89},
        {"id": "curtain-2", "type": "furniture", "subType": "curtain", "name": "主卧窗帘", "x": 1150, "y": 15,
         "width": 220, "height": 10, "depth": 220, "rotation": 0, "color": "#d4d4d4",
         "attachedTo": "w1", "roomId": r["主卧"], "zIndex": 90},
        {"id": "socket-master", "type": "furniture", "subType": "socket", "name": "主卧插座", "x": 1320, "y": 80,
         "width": 10, "height": 10, "depth": 5, "rotation": 0, "color": "#fafafa",
         "roomId": r["主卧"], "zIndex": 91},

        # 衣帽间
        {"id": "rug-closet", "type": "furniture", "subType": "floor", "name": "衣帽间地毯", "x": 1475, "y": 120,
         "width": 220, "height": 180, "depth": 2, "rotation": 0, "color": "#c4c4c4",
         "roomId": r["衣帽间"], "zIndex": 92},
        {"id": "wardrobe-closet1", "type": "furniture", "subType": "wardrobe", "name": "衣帽间衣柜", "x": 1450, "y": 80,
         "width": 200, "height": 60, "depth": 180, "rotation": 0, "color": "#3a3a3a",
         "roomId": r["衣帽间"], "zIndex": 93},
        {"id": "wardrobe-closet2", "type": "furniture", "subType": "wardrobe", "name": "衣帽间衣柜", "x": 1570, "y": 150,
         "width": 50, "height": 110, "depth": 180, "rotation": 90, "color": "#3a3a3a",
         "roomId": r["衣帽间"], "zIndex": 94},
        {"id": "light-closet", "type": "furniture", "subType": "light", "name": "衣帽间灯", "x": 1475, "y": 150,
         "width": 45, "height": 45, "depth": 18, "rotation": 0, "color": "#f5f5f5",
         "roomId": r["衣帽间"], "zIndex": 95},

        # 主卫
        {"id": "bathtub-1", "type": "furniture", "subType": "bathtub", "name": "主卫浴缸", "x": 1450, "y": 300,
         "width": 140, "height": 80, "depth": 60, "rotation": 0, "color": "#e5e5e5",
         "roomId": r["主卫"], "zIndex": 96},
        {"id": "toilet-1", "type": "furniture", "subType": "toilet", "name": "主卫马桶", "x": 1400, "y": 450,
         "width": 40, "height": 65, "depth": 40, "rotation": 0, "color": "#e5e5e5",
         "roomId": r["主卫"], "zIndex": 97},
        {"id": "basin-1", "type": "furniture", "subType": "basin", "name": "主卫洗手台", "x": 1550, "y": 450,
         "width": 55, "height": 45, "depth": 85, "rotation": 90, "color": "#e5e5e5",
         "roomId": r["主卫"], "zIndex": 98},
        {"id": "shower-1", "type": "furniture", "subType": "shower", "name": "主卫淋浴", "x": 1560, "y": 300,
         "width": 70, "height": 70, "depth": 200, "rotation": 90, "color": "#d4d4d4",
         "roomId": r["主卫"], "zIndex": 99},
        {"id": "light-mbath", "type": "furniture", "subType": "light", "name": "主卫灯", "x": 1475, "y": 380,
         "width": 40, "height": 40, "depth": 18, "rotation": 0, "color": "#f5f5f5",
         "roomId": r["主卫"], "zIndex": 100},
        {"id": "sensor-mbath", "type": "furniture", "subType": "sensor", "name": "主卫传感器", "x": 1400, "y": 300,
         "width": 12, "height": 12, "depth": 5, "rotation": 0, "color": "#d4d4d4",
         "roomId": r["主卫"], "zIndex": 101},

        # 次卧1
        {"id": "rug-bed2", "type": "furniture", "subType": "floor", "name": "次卧1地毯", "x": 1430, "y": 700,
         "width": 220, "height": 160, "depth": 2, "rotation": 0, "color": "#bdbdbd",
         "roomId": r["次卧1"], "zIndex": 102},
        {"id": "bed2-1", "type": "furniture", "subType": "bed", "name": "次卧1单人床", "x": 1430, "y": 650,
         "width": 160, "height": 190, "depth": 50, "rotation": 0, "color": "#3a3a3a",
         "roomId": r["次卧1"], "zIndex": 103},
        {"id": "wardrobe-bed2", "type": "furniture", "subType": "wardrobe", "name": "次卧1衣柜", "x": 1340, "y": 550,
         "width": 160, "height": 55, "depth": 180, "rotation": 0, "color": "#3a3a3a",
         "roomId": r["次卧1"], "zIndex": 104},
        {"id": "desk-bed2", "type": "furniture", "subType": "desk", "name": "次卧1书桌", "x": 1560, "y": 700,
         "width": 110, "height": 60, "depth": 72, "rotation": 90, "color": "#2a2a2a",
         "roomId": r["次卧1"], "zIndex": 105},
        {"id": "chair-bed2", "type": "furniture", "subType": "chair", "name": "次卧1椅子", "x": 1480, "y": 700,
         "width": 45, "height": 45, "depth": 80, "rotation": 270, "color": "#737373",
         "roomId": r["次卧1"], "zIndex": 106},
        {"id": "ac-bed2", "type": "furniture", "subType": "ac", "name": "次卧1空调", "x": 1520, "y": 520,
         "width": 80, "height": 26, "depth": 22, "rotation": 0, "color": "#e5e5e5",
         "roomId": r["次卧1"], "zIndex": 107},
        {"id": "light-bed2", "type": "furniture", "subType": "light", "name": "次卧1主灯", "x": 1430, "y": 680,
         "width": 45, "height": 45, "depth": 18, "rotation": 0, "color": "#f5f5f5",
         "roomId": r["次卧1"], "zIndex": 108},
        {"id": "curtain-bed2", "type": "furniture", "subType": "curtain", "name": "次卧1窗帘", "x": 1585, "y": 650,
         "width": 160, "height": 10, "depth": 220, "rotation": 90, "color": "#d4d4d4",
         "attachedTo": "w2", "roomId": r["次卧1"], "zIndex": 109},

        # 次卧2
        {"id": "rug-bed3", "type": "furniture", "subType": "floor", "name": "次卧2地毯", "x": 1430, "y": 1000,
         "width": 220, "height": 160, "depth": 2, "rotation": 0, "color": "#bdbdbd",
         "roomId": r["次卧2"], "zIndex": 110},
        {"id": "bed3-1", "type": "furniture", "subType": "bed", "name": "次卧2单人床", "x": 1430, "y": 950,
         "width": 160, "height": 190, "depth": 50, "rotation": 0, "color": "#3a3a3a",
         "roomId": r["次卧2"], "zIndex": 111},
        {"id": "wardrobe-bed3", "type": "furniture", "subType": "wardrobe", "name": "次卧2衣柜", "x": 1340, "y": 850,
         "width": 160, "height": 55, "depth": 180, "rotation": 0, "color": "#3a3a3a",
         "roomId": r["次卧2"], "zIndex": 112},
        {"id": "desk-bed3", "type": "furniture", "subType": "desk", "name": "次卧2书桌", "x": 1560, "y": 1000,
         "width": 110, "height": 60, "depth": 72, "rotation": 90, "color": "#2a2a2a",
         "roomId": r["次卧2"], "zIndex": 113},
        {"id": "chair-bed3", "type": "furniture", "subType": "chair", "name": "次卧2椅子", "x": 1480, "y": 1000,
         "width": 45, "height": 45, "depth": 80, "rotation": 270, "color": "#737373",
         "roomId": r["次卧2"], "zIndex": 114},
        {"id": "ac-bed3", "type": "furniture", "subType": "ac", "name": "次卧2空调", "x": 1520, "y": 820,
         "width": 80, "height": 26, "depth": 22, "rotation": 0, "color": "#e5e5e5",
         "roomId": r["次卧2"], "zIndex": 115},
        {"id": "light-bed3", "type": "furniture", "subType": "light", "name": "次卧2主灯", "x": 1430, "y": 980,
         "width": 45, "height": 45, "depth": 18, "rotation": 0, "color": "#f5f5f5",
         "roomId": r["次卧2"], "zIndex": 116},
        {"id": "curtain-bed3", "type": "furniture", "subType": "curtain", "name": "次卧2窗帘", "x": 1585, "y": 950,
         "width": 160, "height": 10, "depth": 220, "rotation": 90, "color": "#d4d4d4",
         "attachedTo": "w2", "roomId": r["次卧2"], "zIndex": 117},

        # 公卫
        {"id": "toilet-2", "type": "furniture", "subType": "toilet", "name": "公卫马桶", "x": 1000, "y": 1000,
         "width": 40, "height": 65, "depth": 40, "rotation": 0, "color": "#e5e5e5",
         "roomId": r["公卫"], "zIndex": 118},
        {"id": "basin-2", "type": "furniture", "subType": "basin", "name": "公卫洗手台", "x": 1080, "y": 1040,
         "width": 55, "height": 45, "depth": 85, "rotation": 90, "color": "#e5e5e5",
         "roomId": r["公卫"], "zIndex": 119},
        {"id": "shower-2", "type": "furniture", "subType": "shower", "name": "公卫淋浴", "x": 1000, "y": 880,
         "width": 80, "height": 80, "depth": 200, "rotation": 0, "color": "#d4d4d4",
         "roomId": r["公卫"], "zIndex": 120},
        {"id": "light-bath", "type": "furniture", "subType": "light", "name": "公卫灯", "x": 1040, "y": 950,
         "width": 40, "height": 40, "depth": 18, "rotation": 0, "color": "#f5f5f5",
         "roomId": r["公卫"], "zIndex": 121},
        {"id": "sensor-bath", "type": "furniture", "subType": "sensor", "name": "公卫传感器", "x": 1090, "y": 900,
         "width": 12, "height": 12, "depth": 5, "rotation": 0, "color": "#d4d4d4",
         "roomId": r["公卫"], "zIndex": 122},

        # 走廊
        {"id": "hall-console", "type": "furniture", "subType": "tvunit", "name": "走廊边柜", "x": 1010, "y": 700,
         "width": 120, "height": 35, "depth": 40, "rotation": 90, "color": "#2a2a2a",
         "roomId": r["走廊"], "zIndex": 123},
        {"id": "hall-plant", "type": "furniture", "subType": "planter", "name": "走廊绿植", "x": 1160, "y": 760,
         "width": 40, "height": 40, "depth": 60, "rotation": 0, "color": "#4d5a4d",
         "roomId": r["走廊"], "zIndex": 124},
        {"id": "light-hall", "type": "furniture", "subType": "light", "name": "走廊灯", "x": 1100, "y": 650,
         "width": 45, "height": 45, "depth": 18, "rotation": 0, "color": "#f5f5f5",
         "roomId": r["走廊"], "zIndex": 125},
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
    "light-entry": {
        "type_key": "light",
        "name": "玄关灯",
        "state": {"power": False, "brightness": 60, "color_temp": 4000, "status": "off"},
    },
    "light-dining": {
        "type_key": "light",
        "name": "餐厅吊灯",
        "state": {"power": False, "brightness": 75, "color_temp": 3500, "status": "off"},
    },
    "light-store": {
        "type_key": "light",
        "name": "储物间灯",
        "state": {"power": False, "brightness": 50, "color_temp": 4500, "status": "off"},
    },
    "light-balcony": {
        "type_key": "light",
        "name": "阳台灯",
        "state": {"power": False, "brightness": 60, "color_temp": 4500, "status": "off"},
    },
    "light-closet": {
        "type_key": "light",
        "name": "衣帽间灯",
        "state": {"power": False, "brightness": 60, "color_temp": 4000, "status": "off"},
    },
    "light-mbath": {
        "type_key": "light",
        "name": "主卫灯",
        "state": {"power": False, "brightness": 70, "color_temp": 4500, "status": "off"},
    },
    "light-bed2": {
        "type_key": "light",
        "name": "次卧1主灯",
        "state": {"power": False, "brightness": 60, "color_temp": 4000, "status": "off"},
    },
    "light-bed3": {
        "type_key": "light",
        "name": "次卧2主灯",
        "state": {"power": False, "brightness": 60, "color_temp": 4000, "status": "off"},
    },
    "light-bath": {
        "type_key": "light",
        "name": "公卫灯",
        "state": {"power": False, "brightness": 70, "color_temp": 4500, "status": "off"},
    },
    "light-hall": {
        "type_key": "light",
        "name": "走廊灯",
        "state": {"power": False, "brightness": 50, "color_temp": 4000, "status": "off"},
    },
    "ac-bed2": {
        "type_key": "ac",
        "name": "次卧1空调",
        "state": {"power": False, "mode": "cool", "target_temp": 26, "fan_speed": "auto",
                  "current_temp": 29.0, "indoor_humidity": 56.0, "status": "off"},
    },
    "ac-bed3": {
        "type_key": "ac",
        "name": "次卧2空调",
        "state": {"power": False, "mode": "cool", "target_temp": 26, "fan_speed": "auto",
                  "current_temp": 28.5, "indoor_humidity": 57.0, "status": "off"},
    },
    "curtain-bed2": {
        "type_key": "curtain",
        "name": "次卧1窗帘",
        "state": {"opening": 0, "power": False, "status": "closed"},
    },
    "curtain-bed3": {
        "type_key": "curtain",
        "name": "次卧2窗帘",
        "state": {"opening": 0, "power": False, "status": "closed"},
    },
    "sensor-balcony": {
        "type_key": "sensor",
        "name": "阳台传感器",
        "state": {"temperature": 31.0, "humidity": 60.0, "illuminance": 520.0, "occupancy": False},
    },
    "sensor-mbath": {
        "type_key": "sensor",
        "name": "主卫传感器",
        "state": {"temperature": 28.0, "humidity": 65.0, "illuminance": 210.0, "occupancy": False},
    },
    "sensor-bath": {
        "type_key": "sensor",
        "name": "公卫传感器",
        "state": {"temperature": 28.0, "humidity": 66.0, "illuminance": 200.0, "occupancy": False},
    },
    "socket-kitchen": {
        "type_key": "socket",
        "name": "厨房插座",
        "state": {"power": False, "power_w": 0, "status": "off"},
    },
    "socket-study": {
        "type_key": "socket",
        "name": "书房插座",
        "state": {"power": False, "power_w": 0, "status": "off"},
    },
    "socket-store": {
        "type_key": "socket",
        "name": "储物间插座",
        "state": {"power": False, "power_w": 0, "status": "off"},
    },
    "socket-master": {
        "type_key": "socket",
        "name": "主卧插座",
        "state": {"power": False, "power_w": 0, "status": "off"},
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
    """Upgrade an existing demo home to the 16m x 11m, 4-bedroom layout."""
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

    home.area_m2 = 176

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

    home = Home(name="演示家庭", owner_id=admin.id, area_m2=176)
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
