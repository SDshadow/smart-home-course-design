"""Idempotent demo seed data.

Creates one household, eleven areas, smart device types + furniture
templates, a 168㎡ demo floor plan based on the reference image (equipment
platform, two secondary bedrooms, dining, kitchen, two bathrooms, master
bedroom, living room, entry and balcony), five scenes, automation rules and
settings.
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

DEMO_LAYOUT_VERSION = 6

def _demo_floorplan(rooms: dict[str, int]) -> dict[str, Any]:
    r = rooms
    objects: list[dict[str, Any]] = [
        # 12m x 14m，约 168㎡。上方：设备平台 + 次卧1 + 餐厅 + 厨房；
        # 中部：双卫 + 客厅 + 玄关；下方：主卧 + 次卧2 + 阳台。
        {"id": "w1", "type": "wall", "start": [0, 0], "end": [1200, 0], "depth": 15, "zIndex": 0},
        {"id": "w2", "type": "wall", "start": [1200, 0], "end": [1200, 1400], "depth": 15, "zIndex": 1},
        {"id": "w3", "type": "wall", "start": [1200, 1400], "end": [0, 1400], "depth": 15, "zIndex": 2},
        {"id": "w4", "type": "wall", "start": [0, 1400], "end": [0, 0], "depth": 15, "zIndex": 3},
        {"id": "w5", "type": "wall", "start": [350, 0], "end": [350, 520], "depth": 15, "zIndex": 4},
        {"id": "w6", "type": "wall", "start": [0, 100], "end": [350, 100], "depth": 15, "zIndex": 5},
        {"id": "w7", "type": "wall", "start": [0, 520], "end": [350, 520], "depth": 15, "zIndex": 6},
        {"id": "w8", "type": "wall", "start": [300, 520], "end": [300, 920], "depth": 15, "zIndex": 7},
        {"id": "w9", "type": "wall", "start": [0, 720], "end": [300, 720], "depth": 15, "zIndex": 8},
        {"id": "w10", "type": "wall", "start": [0, 920], "end": [400, 920], "depth": 15, "zIndex": 9},
        {"id": "w11", "type": "wall", "start": [400, 920], "end": [400, 1400], "depth": 15, "zIndex": 10},
        {"id": "w12", "type": "wall", "start": [800, 0], "end": [800, 380], "depth": 15, "zIndex": 11},
        {"id": "w13", "type": "wall", "start": [800, 380], "end": [1200, 380], "depth": 15, "zIndex": 12},
        {"id": "w14", "type": "wall", "start": [800, 770], "end": [1200, 770], "depth": 15, "zIndex": 13},
        {"id": "w15", "type": "wall", "start": [800, 770], "end": [800, 1250], "depth": 15, "zIndex": 14},
        {"id": "w16", "type": "wall", "start": [400, 1250], "end": [1200, 1250], "depth": 15, "zIndex": 15},

        # 门
        {"id": "door-bed1", "type": "door", "subType": "door", "name": "次卧1门", "x": 350, "y": 450,
         "width": 90, "height": 15, "depth": 210, "rotation": 90, "color": "#3a3a3a",
         "attachedTo": "w5", "roomId": r["次卧1"], "zIndex": 16},
        {"id": "door-kitchen", "type": "door", "subType": "door", "name": "厨房门", "x": 800, "y": 320,
         "width": 90, "height": 15, "depth": 210, "rotation": 90, "color": "#3a3a3a",
         "attachedTo": "w12", "roomId": r["厨房"], "zIndex": 17},
        {"id": "door-bath1", "type": "door", "subType": "door", "name": "卫生间1门", "x": 300, "y": 600,
         "width": 80, "height": 15, "depth": 210, "rotation": 90, "color": "#3a3a3a",
         "attachedTo": "w8", "roomId": r["卫生间1"], "zIndex": 18},
        {"id": "door-bath2", "type": "door", "subType": "door", "name": "卫生间2门", "x": 300, "y": 820,
         "width": 80, "height": 15, "depth": 210, "rotation": 90, "color": "#3a3a3a",
         "attachedTo": "w8", "roomId": r["卫生间2"], "zIndex": 19},
        {"id": "door-master", "type": "door", "subType": "door", "name": "主卧门", "x": 350, "y": 920,
         "width": 90, "height": 15, "depth": 210, "rotation": 0, "color": "#3a3a3a",
         "attachedTo": "w10", "roomId": r["主卧"], "zIndex": 20},
        {"id": "door-bed2", "type": "door", "subType": "door", "name": "次卧2门", "x": 1000, "y": 770,
         "width": 90, "height": 15, "depth": 210, "rotation": 0, "color": "#3a3a3a",
         "attachedTo": "w14", "roomId": r["次卧2"], "zIndex": 21},
        {"id": "door-entry", "type": "door", "subType": "door", "name": "入户门", "x": 1200, "y": 550,
         "width": 110, "height": 15, "depth": 210, "rotation": 90, "color": "#1f1f1f",
         "attachedTo": "w2", "roomId": r["玄关"], "zIndex": 22},
        {"id": "door-balcony", "type": "door", "subType": "door", "name": "阳台推拉门", "x": 600, "y": 1250,
         "width": 260, "height": 15, "depth": 210, "rotation": 0, "color": "#1f1f1f",
         "attachedTo": "w16", "roomId": r["阳台"], "zIndex": 23},
        {"id": "door-platform", "type": "door", "subType": "door", "name": "设备平台门", "x": 175, "y": 100,
         "width": 100, "height": 15, "depth": 210, "rotation": 0, "color": "#3a3a3a",
         "attachedTo": "w6", "roomId": r["设备平台"], "zIndex": 24},

        # 窗
        {"id": "window-bed1", "type": "window", "subType": "window", "name": "次卧1窗", "x": 175, "y": 0,
         "width": 180, "height": 10, "depth": 130, "rotation": 0, "color": "#e5e5e5",
         "roomId": r["次卧1"], "zIndex": 25},
        {"id": "window-dining", "type": "window", "subType": "window", "name": "餐厅窗", "x": 575, "y": 0,
         "width": 260, "height": 10, "depth": 140, "rotation": 0, "color": "#e5e5e5",
         "roomId": r["餐厅"], "zIndex": 26},
        {"id": "window-kitchen", "type": "window", "subType": "window", "name": "厨房窗", "x": 1000, "y": 0,
         "width": 180, "height": 10, "depth": 130, "rotation": 0, "color": "#e5e5e5",
         "roomId": r["厨房"], "zIndex": 27},
        {"id": "window-master", "type": "window", "subType": "window", "name": "主卧飘窗", "x": 200, "y": 1400,
         "width": 180, "height": 10, "depth": 140, "rotation": 0, "color": "#e5e5e5",
         "roomId": r["主卧"], "zIndex": 28},
        {"id": "window-balcony", "type": "window", "subType": "window", "name": "阳台窗", "x": 800, "y": 1400,
         "width": 400, "height": 10, "depth": 140, "rotation": 0, "color": "#e5e5e5",
         "roomId": r["阳台"], "zIndex": 29},
        {"id": "window-bath1", "type": "window", "subType": "window", "name": "卫生间1窗", "x": 0, "y": 620,
         "width": 100, "height": 10, "depth": 110, "rotation": 90, "color": "#e5e5e5",
         "roomId": r["卫生间1"], "zIndex": 30},
        {"id": "window-bath2", "type": "window", "subType": "window", "name": "卫生间2窗", "x": 0, "y": 820,
         "width": 100, "height": 10, "depth": 110, "rotation": 90, "color": "#e5e5e5",
         "roomId": r["卫生间2"], "zIndex": 31},
        {"id": "window-bed2", "type": "window", "subType": "window", "name": "次卧2窗", "x": 1200, "y": 1000,
         "width": 160, "height": 10, "depth": 140, "rotation": 90, "color": "#e5e5e5",
         "roomId": r["次卧2"], "zIndex": 32},
        {"id": "window-bed2-balcony", "type": "window", "subType": "window", "name": "次卧2阳台窗", "x": 1000, "y": 1250,
         "width": 160, "height": 10, "depth": 140, "rotation": 0, "color": "#e5e5e5",
         "roomId": r["次卧2"], "zIndex": 33},

        # 设备平台
        {"id": "equip-ac", "type": "furniture", "subType": "ac", "name": "设备平台空调外机", "x": 175, "y": 50,
         "width": 120, "height": 60, "depth": 80, "rotation": 0, "color": "#a3a3a3",
         "roomId": r["设备平台"], "zIndex": 34},
        {"id": "light-11", "type": "furniture", "subType": "light", "name": "设备平台灯", "x": 175, "y": 50,
         "width": 40, "height": 40, "depth": 18, "rotation": 0, "color": "#f5f5f5",
         "roomId": r["设备平台"], "zIndex": 35},
        {"id": "socket-6", "type": "furniture", "subType": "socket", "name": "设备平台插座", "x": 300, "y": 50,
         "width": 10, "height": 10, "depth": 5, "rotation": 0, "color": "#fafafa",
         "roomId": r["设备平台"], "zIndex": 36},

        # 次卧1
        {"id": "rug-bed1", "type": "furniture", "subType": "floor", "name": "次卧1地毯", "x": 175, "y": 330,
         "width": 240, "height": 260, "depth": 2, "rotation": 0, "color": "#bdbdbd",
         "roomId": r["次卧1"], "zIndex": 37},
        {"id": "bed1-1", "type": "furniture", "subType": "bed", "name": "次卧1双人床", "x": 175, "y": 300,
         "width": 180, "height": 200, "depth": 50, "rotation": 0, "color": "#3a3a3a",
         "roomId": r["次卧1"], "zIndex": 38},
        {"id": "wardrobe-bed1", "type": "furniture", "subType": "wardrobe", "name": "次卧1衣柜", "x": 310, "y": 420,
         "width": 80, "height": 160, "depth": 180, "rotation": 0, "color": "#3a3a3a",
         "roomId": r["次卧1"], "zIndex": 39},
        {"id": "desk-bed1", "type": "furniture", "subType": "desk", "name": "次卧1书桌", "x": 90, "y": 450,
         "width": 120, "height": 60, "depth": 72, "rotation": 0, "color": "#2a2a2a",
         "roomId": r["次卧1"], "zIndex": 40},
        {"id": "chair-bed1", "type": "furniture", "subType": "chair", "name": "次卧1椅子", "x": 90, "y": 390,
         "width": 45, "height": 45, "depth": 80, "rotation": 180, "color": "#737373",
         "roomId": r["次卧1"], "zIndex": 41},
        {"id": "ac-3", "type": "furniture", "subType": "ac", "name": "次卧1空调", "x": 90, "y": 130,
         "width": 80, "height": 26, "depth": 22, "rotation": 0, "color": "#e5e5e5",
         "roomId": r["次卧1"], "zIndex": 42},
        {"id": "light-3", "type": "furniture", "subType": "light", "name": "次卧1主灯", "x": 175, "y": 300,
         "width": 45, "height": 45, "depth": 18, "rotation": 0, "color": "#f5f5f5",
         "roomId": r["次卧1"], "zIndex": 43},
        {"id": "curtain-1", "type": "furniture", "subType": "curtain", "name": "次卧1窗帘", "x": 175, "y": 15,
         "width": 180, "height": 10, "depth": 220, "rotation": 0, "color": "#d4d4d4",
         "attachedTo": "w1", "roomId": r["次卧1"], "zIndex": 44},
        {"id": "socket-bed1", "type": "furniture", "subType": "socket", "name": "次卧1插座", "x": 320, "y": 160,
         "width": 10, "height": 10, "depth": 5, "rotation": 0, "color": "#fafafa",
         "roomId": r["次卧1"], "zIndex": 45},

        # 餐厅
        {"id": "rug-dining", "type": "furniture", "subType": "floor", "name": "餐厅地毯", "x": 575, "y": 300,
         "width": 360, "height": 280, "depth": 2, "rotation": 0, "color": "#c4c4c4",
         "roomId": r["餐厅"], "zIndex": 46},
        {"id": "dining-1", "type": "furniture", "subType": "table", "name": "餐桌", "x": 575, "y": 300,
         "width": 200, "height": 120, "depth": 76, "rotation": 0, "color": "#3a3a3a",
         "roomId": r["餐厅"], "zIndex": 47},
        {"id": "chair-1", "type": "furniture", "subType": "chair", "name": "餐椅", "x": 520, "y": 210,
         "width": 45, "height": 45, "depth": 90, "rotation": 180, "color": "#737373",
         "roomId": r["餐厅"], "zIndex": 48},
        {"id": "chair-2", "type": "furniture", "subType": "chair", "name": "餐椅", "x": 630, "y": 210,
         "width": 45, "height": 45, "depth": 90, "rotation": 180, "color": "#737373",
         "roomId": r["餐厅"], "zIndex": 49},
        {"id": "chair-3", "type": "furniture", "subType": "chair", "name": "餐椅", "x": 520, "y": 390,
         "width": 45, "height": 45, "depth": 90, "rotation": 0, "color": "#737373",
         "roomId": r["餐厅"], "zIndex": 50},
        {"id": "chair-4", "type": "furniture", "subType": "chair", "name": "餐椅", "x": 630, "y": 390,
         "width": 45, "height": 45, "depth": 90, "rotation": 0, "color": "#737373",
         "roomId": r["餐厅"], "zIndex": 51},
        {"id": "chair-5", "type": "furniture", "subType": "chair", "name": "餐椅", "x": 450, "y": 300,
         "width": 45, "height": 45, "depth": 90, "rotation": 90, "color": "#737373",
         "roomId": r["餐厅"], "zIndex": 52},
        {"id": "chair-6", "type": "furniture", "subType": "chair", "name": "餐椅", "x": 700, "y": 300,
         "width": 45, "height": 45, "depth": 90, "rotation": 270, "color": "#737373",
         "roomId": r["餐厅"], "zIndex": 53},
        {"id": "sideboard-1", "type": "furniture", "subType": "tvunit", "name": "餐边柜", "x": 575, "y": 130,
         "width": 180, "height": 40, "depth": 55, "rotation": 0, "color": "#2a2a2a",
         "roomId": r["餐厅"], "zIndex": 54},
        {"id": "light-5", "type": "furniture", "subType": "light", "name": "餐厅吊灯", "x": 575, "y": 300,
         "width": 60, "height": 60, "depth": 18, "rotation": 0, "color": "#f5f5f5",
         "roomId": r["餐厅"], "zIndex": 55},
        {"id": "curtain-5", "type": "furniture", "subType": "curtain", "name": "餐厅窗帘", "x": 575, "y": 15,
         "width": 260, "height": 10, "depth": 220, "rotation": 0, "color": "#d4d4d4",
         "attachedTo": "w1", "roomId": r["餐厅"], "zIndex": 56},
        {"id": "plant-dining", "type": "furniture", "subType": "planter", "name": "餐厅绿植", "x": 750, "y": 450,
         "width": 45, "height": 45, "depth": 70, "rotation": 0, "color": "#4d5a4d",
         "roomId": r["餐厅"], "zIndex": 57},
        {"id": "socket-dining", "type": "furniture", "subType": "socket", "name": "餐厅插座", "x": 760, "y": 150,
         "width": 10, "height": 10, "depth": 5, "rotation": 0, "color": "#fafafa",
         "roomId": r["餐厅"], "zIndex": 58},
        {"id": "sensor-dining", "type": "furniture", "subType": "sensor", "name": "餐厅传感器", "x": 380, "y": 480,
         "width": 12, "height": 12, "depth": 5, "rotation": 0, "color": "#d4d4d4",
         "roomId": r["餐厅"], "zIndex": 59},

        # 厨房
        {"id": "counter-1", "type": "furniture", "subType": "counter", "name": "厨房台面", "x": 1000, "y": 60,
         "width": 360, "height": 60, "depth": 90, "rotation": 0, "color": "#3a3a3a",
         "roomId": r["厨房"], "zIndex": 60},
        {"id": "stove-1", "type": "furniture", "subType": "stove", "name": "灶台", "x": 900, "y": 150,
         "width": 70, "height": 70, "depth": 90, "rotation": 0, "color": "#1c1c1c",
         "roomId": r["厨房"], "zIndex": 61},
        {"id": "sink-1", "type": "furniture", "subType": "sink", "name": "水槽", "x": 1100, "y": 150,
         "width": 70, "height": 55, "depth": 85, "rotation": 0, "color": "#a3a3a3",
         "roomId": r["厨房"], "zIndex": 62},
        {"id": "fridge-1", "type": "furniture", "subType": "fridge", "name": "冰箱", "x": 1150, "y": 320,
         "width": 80, "height": 80, "depth": 170, "rotation": 0, "color": "#d4d4d4",
         "roomId": r["厨房"], "zIndex": 63},
        {"id": "light-4", "type": "furniture", "subType": "light", "name": "厨房主灯", "x": 1000, "y": 200,
         "width": 50, "height": 50, "depth": 18, "rotation": 0, "color": "#f5f5f5",
         "roomId": r["厨房"], "zIndex": 64},
        {"id": "socket-2", "type": "furniture", "subType": "socket", "name": "厨房插座", "x": 850, "y": 60,
         "width": 10, "height": 10, "depth": 5, "rotation": 0, "color": "#fafafa",
         "roomId": r["厨房"], "zIndex": 65},

        # 卫生间1
        {"id": "bathtub-1", "type": "furniture", "subType": "bathtub", "name": "卫生间1浴缸", "x": 150, "y": 620,
         "width": 140, "height": 80, "depth": 60, "rotation": 0, "color": "#e5e5e5",
         "roomId": r["卫生间1"], "zIndex": 66},
        {"id": "toilet-1", "type": "furniture", "subType": "toilet", "name": "卫生间1马桶", "x": 50, "y": 680,
         "width": 40, "height": 65, "depth": 40, "rotation": 0, "color": "#e5e5e5",
         "roomId": r["卫生间1"], "zIndex": 67},
        {"id": "basin-1", "type": "furniture", "subType": "basin", "name": "卫生间1洗手台", "x": 250, "y": 680,
         "width": 55, "height": 45, "depth": 85, "rotation": 90, "color": "#e5e5e5",
         "roomId": r["卫生间1"], "zIndex": 68},
        {"id": "shower-1", "type": "furniture", "subType": "shower", "name": "卫生间1淋浴", "x": 260, "y": 570,
         "width": 60, "height": 60, "depth": 200, "rotation": 0, "color": "#d4d4d4",
         "roomId": r["卫生间1"], "zIndex": 69},
        {"id": "light-8", "type": "furniture", "subType": "light", "name": "卫生间1灯", "x": 150, "y": 620,
         "width": 40, "height": 40, "depth": 18, "rotation": 0, "color": "#f5f5f5",
         "roomId": r["卫生间1"], "zIndex": 70},
        {"id": "sensor-3", "type": "furniture", "subType": "sensor", "name": "卫生间1传感器", "x": 50, "y": 550,
         "width": 12, "height": 12, "depth": 5, "rotation": 0, "color": "#d4d4d4",
         "roomId": r["卫生间1"], "zIndex": 71},

        # 卫生间2
        {"id": "bathtub-2", "type": "furniture", "subType": "bathtub", "name": "卫生间2浴缸", "x": 150, "y": 820,
         "width": 140, "height": 80, "depth": 60, "rotation": 0, "color": "#e5e5e5",
         "roomId": r["卫生间2"], "zIndex": 72},
        {"id": "toilet-2", "type": "furniture", "subType": "toilet", "name": "卫生间2马桶", "x": 50, "y": 880,
         "width": 40, "height": 65, "depth": 40, "rotation": 0, "color": "#e5e5e5",
         "roomId": r["卫生间2"], "zIndex": 73},
        {"id": "basin-2", "type": "furniture", "subType": "basin", "name": "卫生间2洗手台", "x": 250, "y": 880,
         "width": 55, "height": 45, "depth": 85, "rotation": 90, "color": "#e5e5e5",
         "roomId": r["卫生间2"], "zIndex": 74},
        {"id": "shower-2", "type": "furniture", "subType": "shower", "name": "卫生间2淋浴", "x": 260, "y": 770,
         "width": 60, "height": 60, "depth": 200, "rotation": 0, "color": "#d4d4d4",
         "roomId": r["卫生间2"], "zIndex": 75},
        {"id": "light-9", "type": "furniture", "subType": "light", "name": "卫生间2灯", "x": 150, "y": 820,
         "width": 40, "height": 40, "depth": 18, "rotation": 0, "color": "#f5f5f5",
         "roomId": r["卫生间2"], "zIndex": 76},
        {"id": "sensor-4", "type": "furniture", "subType": "sensor", "name": "卫生间2传感器", "x": 50, "y": 750,
         "width": 12, "height": 12, "depth": 5, "rotation": 0, "color": "#d4d4d4",
         "roomId": r["卫生间2"], "zIndex": 77},

        # 主卧
        {"id": "rug-master", "type": "furniture", "subType": "floor", "name": "主卧地毯", "x": 200, "y": 1150,
         "width": 300, "height": 320, "depth": 2, "rotation": 0, "color": "#c4c4c4",
         "roomId": r["主卧"], "zIndex": 78},
        {"id": "bed-master", "type": "furniture", "subType": "bed", "name": "主卧双人床", "x": 180, "y": 1150,
         "width": 220, "height": 200, "depth": 55, "rotation": 90, "color": "#3a3a3a",
         "roomId": r["主卧"], "zIndex": 79},
        {"id": "side-1", "type": "furniture", "subType": "table", "name": "主卧床头柜", "x": 50, "y": 1040,
         "width": 50, "height": 45, "depth": 45, "rotation": 0, "color": "#2a2a2a",
         "roomId": r["主卧"], "zIndex": 80},
        {"id": "side-2", "type": "furniture", "subType": "table", "name": "主卧床头柜", "x": 50, "y": 1260,
         "width": 50, "height": 45, "depth": 45, "rotation": 0, "color": "#2a2a2a",
         "roomId": r["主卧"], "zIndex": 81},
        {"id": "wardrobe-master", "type": "furniture", "subType": "wardrobe", "name": "主卧衣柜", "x": 350, "y": 1300,
         "width": 80, "height": 160, "depth": 180, "rotation": 0, "color": "#3a3a3a",
         "roomId": r["主卧"], "zIndex": 82},
        {"id": "ac-2", "type": "furniture", "subType": "ac", "name": "主卧空调", "x": 200, "y": 940,
         "width": 100, "height": 28, "depth": 22, "rotation": 0, "color": "#e5e5e5",
         "roomId": r["主卧"], "zIndex": 83},
        {"id": "light-2", "type": "furniture", "subType": "light", "name": "主卧主灯", "x": 200, "y": 1150,
         "width": 55, "height": 55, "depth": 18, "rotation": 0, "color": "#f5f5f5",
         "roomId": r["主卧"], "zIndex": 84},
        {"id": "curtain-2", "type": "furniture", "subType": "curtain", "name": "主卧窗帘", "x": 200, "y": 1385,
         "width": 200, "height": 10, "depth": 220, "rotation": 0, "color": "#d4d4d4",
         "attachedTo": "w3", "roomId": r["主卧"], "zIndex": 85},
        {"id": "socket-3", "type": "furniture", "subType": "socket", "name": "主卧插座", "x": 380, "y": 1000,
         "width": 10, "height": 10, "depth": 5, "rotation": 0, "color": "#fafafa",
         "roomId": r["主卧"], "zIndex": 86},

        # 客厅
        {"id": "rug-living", "type": "furniture", "subType": "floor", "name": "客厅地毯", "x": 560, "y": 720,
         "width": 440, "height": 340, "depth": 2, "rotation": 0, "color": "#bdbdbd",
         "roomId": r["客厅"], "zIndex": 87},
        {"id": "tvunit-1", "type": "furniture", "subType": "tvunit", "name": "电视柜", "x": 330, "y": 720,
         "width": 200, "height": 40, "depth": 55, "rotation": 90, "color": "#2a2a2a",
         "roomId": r["客厅"], "zIndex": 88},
        {"id": "tv-1", "type": "furniture", "subType": "tv", "name": "客厅电视", "x": 350, "y": 720,
         "width": 150, "height": 24, "depth": 90, "rotation": 90, "color": "#0f0f0f",
         "roomId": r["客厅"], "zIndex": 89},
        {"id": "sofa-1", "type": "furniture", "subType": "sofa", "name": "布艺沙发", "x": 650, "y": 720,
         "width": 260, "height": 90, "depth": 82, "rotation": 270, "color": "#8a8a8a",
         "roomId": r["客厅"], "zIndex": 90},
        {"id": "coffee-1", "type": "furniture", "subType": "table", "name": "茶几", "x": 500, "y": 720,
         "width": 140, "height": 70, "depth": 45, "rotation": 0, "color": "#2a2a2a",
         "roomId": r["客厅"], "zIndex": 91},
        {"id": "chair-living", "type": "furniture", "subType": "chair", "name": "单人椅", "x": 650, "y": 880,
         "width": 60, "height": 60, "depth": 85, "rotation": 315, "color": "#737373",
         "roomId": r["客厅"], "zIndex": 92},
        {"id": "ac-1", "type": "furniture", "subType": "ac", "name": "客厅空调", "x": 750, "y": 1100,
         "width": 100, "height": 28, "depth": 22, "rotation": 90, "color": "#e5e5e5",
         "roomId": r["客厅"], "zIndex": 93},
        {"id": "light-1", "type": "furniture", "subType": "light", "name": "客厅主灯", "x": 560, "y": 720,
         "width": 60, "height": 60, "depth": 18, "rotation": 0, "color": "#f5f5f5",
         "roomId": r["客厅"], "zIndex": 94},
        {"id": "plant-living", "type": "furniture", "subType": "planter", "name": "客厅绿植", "x": 750, "y": 1180,
         "width": 45, "height": 45, "depth": 70, "rotation": 0, "color": "#4d5a4d",
         "roomId": r["客厅"], "zIndex": 95},
        {"id": "dehumidifier-1", "type": "furniture", "subType": "dehumidifier", "name": "客厅除湿机", "x": 430, "y": 1000,
         "width": 45, "height": 45, "depth": 70, "rotation": 0, "color": "#a3a3a3",
         "roomId": r["客厅"], "zIndex": 96},
        {"id": "socket-1", "type": "furniture", "subType": "socket", "name": "电视柜插座", "x": 760, "y": 600,
         "width": 10, "height": 10, "depth": 5, "rotation": 0, "color": "#fafafa",
         "roomId": r["客厅"], "zIndex": 97},
        {"id": "sensor-1", "type": "furniture", "subType": "sensor", "name": "客厅环境传感器", "x": 720, "y": 1050,
         "width": 12, "height": 12, "depth": 5, "rotation": 0, "color": "#d4d4d4",
         "roomId": r["客厅"], "zIndex": 98},
        {"id": "curtain-3", "type": "furniture", "subType": "curtain", "name": "客厅窗帘", "x": 600, "y": 1235,
         "width": 260, "height": 10, "depth": 220, "rotation": 0, "color": "#d4d4d4",
         "attachedTo": "w16", "roomId": r["客厅"], "zIndex": 99},

        # 玄关
        {"id": "rug-entry", "type": "furniture", "subType": "floor", "name": "玄关地毯", "x": 1000, "y": 550,
         "width": 240, "height": 200, "depth": 2, "rotation": 0, "color": "#bdbdbd",
         "roomId": r["玄关"], "zIndex": 100},
        {"id": "shoe-entry", "type": "furniture", "subType": "tvunit", "name": "玄关鞋柜", "x": 1150, "y": 450,
         "width": 80, "height": 160, "depth": 55, "rotation": 90, "color": "#3a3a3a",
         "roomId": r["玄关"], "zIndex": 101},
        {"id": "console-entry", "type": "furniture", "subType": "table", "name": "玄关边桌", "x": 900, "y": 430,
         "width": 120, "height": 40, "depth": 45, "rotation": 0, "color": "#2a2a2a",
         "roomId": r["玄关"], "zIndex": 102},
        {"id": "plant-entry", "type": "furniture", "subType": "planter", "name": "玄关绿植", "x": 1150, "y": 700,
         "width": 40, "height": 40, "depth": 60, "rotation": 0, "color": "#4d5a4d",
         "roomId": r["玄关"], "zIndex": 103},
        {"id": "light-7", "type": "furniture", "subType": "light", "name": "玄关灯", "x": 1000, "y": 550,
         "width": 50, "height": 50, "depth": 18, "rotation": 0, "color": "#f5f5f5",
         "roomId": r["玄关"], "zIndex": 104},
        {"id": "socket-5", "type": "furniture", "subType": "socket", "name": "玄关插座", "x": 1180, "y": 650,
         "width": 10, "height": 10, "depth": 5, "rotation": 0, "color": "#fafafa",
         "roomId": r["玄关"], "zIndex": 105},
        {"id": "sensor-entry", "type": "furniture", "subType": "sensor", "name": "玄关传感器", "x": 850, "y": 500,
         "width": 12, "height": 12, "depth": 5, "rotation": 0, "color": "#d4d4d4",
         "roomId": r["玄关"], "zIndex": 106},

        # 次卧2
        {"id": "rug-bed2", "type": "furniture", "subType": "floor", "name": "次卧2地毯", "x": 1000, "y": 1050,
         "width": 260, "height": 240, "depth": 2, "rotation": 0, "color": "#bdbdbd",
         "roomId": r["次卧2"], "zIndex": 107},
        {"id": "bed2-1", "type": "furniture", "subType": "bed", "name": "次卧2双人床", "x": 1000, "y": 1050,
         "width": 180, "height": 200, "depth": 50, "rotation": 0, "color": "#3a3a3a",
         "roomId": r["次卧2"], "zIndex": 108},
        {"id": "wardrobe-bed2", "type": "furniture", "subType": "wardrobe", "name": "次卧2衣柜", "x": 1150, "y": 850,
         "width": 80, "height": 160, "depth": 180, "rotation": 0, "color": "#3a3a3a",
         "roomId": r["次卧2"], "zIndex": 109},
        {"id": "desk-bed2", "type": "furniture", "subType": "desk", "name": "次卧2书桌", "x": 850, "y": 1180,
         "width": 110, "height": 60, "depth": 72, "rotation": 90, "color": "#2a2a2a",
         "roomId": r["次卧2"], "zIndex": 110},
        {"id": "chair-bed2", "type": "furniture", "subType": "chair", "name": "次卧2椅子", "x": 880, "y": 1180,
         "width": 45, "height": 45, "depth": 80, "rotation": 270, "color": "#737373",
         "roomId": r["次卧2"], "zIndex": 111},
        {"id": "ac-4", "type": "furniture", "subType": "ac", "name": "次卧2空调", "x": 900, "y": 800,
         "width": 80, "height": 26, "depth": 22, "rotation": 0, "color": "#e5e5e5",
         "roomId": r["次卧2"], "zIndex": 112},
        {"id": "light-6", "type": "furniture", "subType": "light", "name": "次卧2主灯", "x": 1000, "y": 1050,
         "width": 45, "height": 45, "depth": 18, "rotation": 0, "color": "#f5f5f5",
         "roomId": r["次卧2"], "zIndex": 113},
        {"id": "curtain-4", "type": "furniture", "subType": "curtain", "name": "次卧2窗帘", "x": 1185, "y": 1000,
         "width": 160, "height": 10, "depth": 220, "rotation": 90, "color": "#d4d4d4",
         "attachedTo": "w2", "roomId": r["次卧2"], "zIndex": 114},
        {"id": "socket-4", "type": "furniture", "subType": "socket", "name": "次卧2插座", "x": 1180, "y": 1150,
         "width": 10, "height": 10, "depth": 5, "rotation": 0, "color": "#fafafa",
         "roomId": r["次卧2"], "zIndex": 115},

        # 阳台
        {"id": "cabinet-balcony", "type": "furniture", "subType": "tvunit", "name": "阳台柜", "x": 500, "y": 1320,
         "width": 160, "height": 40, "depth": 50, "rotation": 0, "color": "#3a3a3a",
         "roomId": r["阳台"], "zIndex": 116},
        {"id": "chair-balcony", "type": "furniture", "subType": "chair", "name": "阳台椅", "x": 700, "y": 1320,
         "width": 55, "height": 55, "depth": 80, "rotation": 0, "color": "#737373",
         "roomId": r["阳台"], "zIndex": 117},
        {"id": "plant-balcony1", "type": "furniture", "subType": "planter", "name": "阳台绿植", "x": 950, "y": 1320,
         "width": 45, "height": 45, "depth": 70, "rotation": 0, "color": "#4d5a4d",
         "roomId": r["阳台"], "zIndex": 118},
        {"id": "plant-balcony2", "type": "furniture", "subType": "planter", "name": "阳台绿植", "x": 1050, "y": 1320,
         "width": 45, "height": 45, "depth": 70, "rotation": 0, "color": "#4d5a4d",
         "roomId": r["阳台"], "zIndex": 119},
        {"id": "washer-balcony", "type": "furniture", "subType": "fridge", "name": "阳台洗衣机", "x": 1150, "y": 1320,
         "width": 60, "height": 60, "depth": 85, "rotation": 0, "color": "#d4d4d4",
         "roomId": r["阳台"], "zIndex": 120},
        {"id": "light-10", "type": "furniture", "subType": "light", "name": "阳台灯", "x": 800, "y": 1320,
         "width": 45, "height": 45, "depth": 18, "rotation": 0, "color": "#f5f5f5",
         "roomId": r["阳台"], "zIndex": 121},
        {"id": "sensor-2", "type": "furniture", "subType": "sensor", "name": "阳台传感器", "x": 900, "y": 1280,
         "width": 12, "height": 12, "depth": 5, "rotation": 0, "color": "#d4d4d4",
         "roomId": r["阳台"], "zIndex": 122},
        {"id": "socket-7", "type": "furniture", "subType": "socket", "name": "阳台插座", "x": 1190, "y": 1300,
         "width": 10, "height": 10, "depth": 5, "rotation": 0, "color": "#fafafa",
         "roomId": r["阳台"], "zIndex": 123},
    ]
    return {"version": 1, "objects": objects}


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
        "name": "客厅空调",
        "state": {"power": False, "mode": "cool", "target_temp": 26, "fan_speed": "auto",
                  "current_temp": 29.5, "indoor_humidity": 58.0, "status": "off"},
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
