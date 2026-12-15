from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "week13" / "assets"
OUT.mkdir(parents=True, exist_ok=True)

FONT = r"C:\Windows\Fonts\msyh.ttc"
FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"


def font(size, bold=False):
    return ImageFont.truetype(FONT_BOLD if bold else FONT, size)


def center(draw, box, text, f, fill="#111827"):
    x0, y0, x1, y1 = box
    bbox = draw.textbbox((0, 0), text, font=f)
    draw.text(
        ((x0 + x1 - bbox[2] + bbox[0]) / 2, (y0 + y1 - bbox[3] + bbox[1]) / 2),
        text,
        font=f,
        fill=fill,
    )


def box(draw, xy, text, fill="#ffffff", outline="#334155", f=None, radius=16, width=3):
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)
    if text:
        center(draw, xy, text, f or font(22), fill="#0f172a")


def arrow(draw, start, end, color="#475569", width=3):
    draw.line([start, end], fill=color, width=width)
    x, y = end
    draw.polygon([(x, y), (x - 9, y - 5), (x - 9, y + 5)], fill=color)


def architecture():
    img = Image.new("RGB", (1600, 1040), "#f5f1ea")
    d = ImageDraw.Draw(img)
    d.text((800, 42), "智能家居系统总体架构（迭代二 · 可运行版本1）", font=font(36, True), fill="#0f172a", anchor="mm")

    box(d, (50, 95, 1550, 285), "", fill="#eef2ff", outline="#6366f1")
    d.text((75, 112), "展示层 / 浏览器 React 19 + Vite", font=font(24, True), fill="#3730a3")
    for label, x0, w in [
        ("2D 平面编辑器", 75, 270),
        ("3D 全景视图", 365, 270),
        ("设备中心 / 控制面板", 655, 300),
        ("状态看板 / 历史曲线", 975, 280),
        ("WebSocket 客户端", 1275, 250),
    ]:
        box(d, (x0, 165, x0 + w, 245), label, fill="#ffffff", outline="#818cf8", f=font(20))
    d.text((78, 255), "Zustand：设备状态投影 / 房间筛选 / 只读全景", font=font(17), fill="#4338ca")

    box(d, (50, 345, 1550, 500), "", fill="#ecfdf5", outline="#10b981")
    d.text((75, 360), "FastAPI 接入层（统一 /api 前缀）", font=font(24, True), fill="#047857")
    for label, x0 in [
        ("auth 登录", 75),
        ("floorplan 户型", 365),
        ("furniture 图元", 655),
        ("devices 设备命令", 945),
        ("ws 实时推送", 1235),
    ]:
        box(d, (x0, 405, x0 + 270, 475), label, fill="#ffffff", outline="#34d399", f=font(20))

    box(d, (50, 560, 1550, 720), "", fill="#fff7ed", outline="#f59e0b")
    d.text((75, 575), "控制与服务层", font=font(24, True), fill="#b45309")
    for label, x0 in [
        ("FloorplanService\n版本 / 校验 / 投影", 75),
        ("CommandService\n能力校验 / 幂等 / 重试", 455),
        ("EntityService\n设备状态 / 实体同步", 835),
        ("ConnectionManager\nWebSocket 广播", 1215),
    ]:
        box(d, (x0, 620, x0 + 320, 700), label, fill="#ffffff", outline="#fbbf24", f=font(18))

    box(d, (50, 790, 900, 990), "", fill="#eff6ff", outline="#3b82f6")
    d.text((75, 805), "数据层：PostgreSQL 16 / SQLite", font=font(23, True), fill="#1d4ed8")
    d.text(
        (75, 850),
        "users · homes · rooms · floorplans\nfurniture_types · furniture · devices\ncommands · device_state_logs",
        font=font(21),
        fill="#1e3a8a",
        spacing=12,
    )

    box(d, (940, 790, 1550, 990), "", fill="#fdf2f8", outline="#db2777")
    d.text((965, 805), "设备适配层", font=font(23, True), fill="#9d174d")
    d.text(
        (965, 850),
        "能力元数据驱动\n模拟执行 + 超时 / 重试 / 离线\n状态回写 + 命令结果广播",
        font=font(21),
        fill="#831843",
        spacing=12,
    )

    for y0, y1 in [(285, 345), (500, 560), (720, 790)]:
        arrow(d, (800, y0), (800, y1))

    img.save(OUT / "architecture.png", quality=95)


def er_diagram():
    img = Image.new("RGB", (1600, 1180), "#ffffff")
    d = ImageDraw.Draw(img)
    d.text((800, 40), "迭代二核心数据表 E-R 图", font=font(36, True), fill="#0f172a", anchor="mm")

    tables = {
        "users": ((50, 100, 330, 300), ["id  PK", "username  UK", "password_hash", "role"]),
        "homes": ((50, 360, 330, 560), ["id  PK", "owner_id  FK", "name", "area_m2"]),
        "rooms": ((50, 620, 330, 800), ["id  PK", "home_id  FK", "name", "sort_order"]),
        "floorplans": ((430, 100, 790, 320), ["id  PK", "home_id  FK / UK", "revision", "data  JSON"]),
        "furniture_types": ((430, 380, 790, 650), ["id  PK", "key  UK", "name / category", "capabilities JSON", "model JSON"]),
        "furniture": ((430, 710, 790, 1000), ["id  PK", "home_id  FK", "object_id  UK", "room_id  FK", "type_key  FK", "x / y / rotation"]),
        "devices": ((1000, 100, 1340, 380), ["id  PK", "home_id  FK", "furniture_id  FK", "object_id  UK", "type_key", "state JSON"]),
        "commands": ((1000, 440, 1340, 700), ["id  PK", "device_id  FK", "request_id  UK", "capability / value", "status / retries"]),
        "device_state_logs": ((1000, 760, 1340, 1000), ["id  PK", "device_id  FK", "capability", "value / source", "ts"]),
    }

    for name, (xy, fields) in tables.items():
        x0, y0, x1, y1 = xy
        d.rounded_rectangle(xy, radius=14, fill="#f8fafc", outline="#334155", width=3)
        d.rectangle((x0, y0, x1, y0 + 46), fill="#e2e8f0")
        d.text((x0 + 18, y0 + 10), name, font=font(22, True), fill="#0f172a")
        for i, field in enumerate(fields):
            d.text((x0 + 18, y0 + 60 + i * 28), field, font=font(18), fill="#334155")

    def connect(points, label="", label_pos=None):
        d.line(points, fill="#64748b", width=3)
        if label and label_pos:
            d.text(label_pos, label, font=font(18, True), fill="#475569")

    connect([(190, 300), (190, 360)], "1", (200, 320))
    connect([(190, 560), (190, 620)], "1", (200, 580))
    connect([(330, 430), (380, 430), (380, 200), (430, 200)], "1", (340, 410))
    connect([(330, 500), (380, 500), (380, 850), (430, 850)], "1:N", (340, 480))
    connect([(330, 700), (380, 700), (380, 920), (430, 920)], "1:N", (340, 680))
    connect([(610, 650), (610, 710)], "1:N", (620, 675))
    connect([(790, 780), (890, 780), (890, 240), (1000, 240)], "1:1", (900, 300))
    connect([(1170, 380), (1170, 440)], "1:N", (1180, 405))
    connect([(1340, 300), (1390, 300), (1390, 880), (1340, 880)], "1:N", (1350, 290))

    note = (
        "说明：floorplans.data 保存 Home3D 文档（version + objects，厘米）；furniture 为图元检索投影；"
        "devices.state 是设备状态唯一真源，commands 与 device_state_logs 记录命令和状态历史。"
    )
    d.text((60, 1050), note, font=font(18), fill="#334155")
    d.text(
        (60, 1090),
        "保存户型时在同一事务内同步 furniture / devices；删除图元会级联删除对应设备；前端只做 WebSocket 状态投影。",
        font=font(18),
        fill="#334155",
    )

    img.save(OUT / "er.png", quality=95)


if __name__ == "__main__":
    architecture()
    er_diagram()
    print("generated", OUT / "architecture.png", OUT / "er.png")
