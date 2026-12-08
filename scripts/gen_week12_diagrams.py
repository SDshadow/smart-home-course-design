from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "week12" / "assets"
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
    img = Image.new("RGB", (1600, 980), "#f5f1ea")
    d = ImageDraw.Draw(img)
    d.text((800, 42), "智能家居系统总体架构（迭代一）", font=font(38, True), fill="#0f172a", anchor="mm")

    box(d, (60, 100, 1540, 260), "", fill="#eef2ff", outline="#6366f1")
    d.text((85, 118), "浏览器 / React 19 + Vite", font=font(24, True), fill="#3730a3")
    for label, x0 in [
        ("Canvas2D 平面编辑器", 90),
        ("组件库 / 属性面板", 470),
        ("Zustand 状态", 850),
        ("WebSocket 客户端", 1170),
    ]:
        box(d, (x0, 158, x0 + 330, 232), label, fill="#ffffff", outline="#818cf8", f=font(21))

    box(d, (60, 320, 1540, 470), "", fill="#ecfdf5", outline="#10b981")
    d.text((85, 336), "FastAPI 接入层", font=font(24, True), fill="#047857")
    for label, x0 in [
        ("auth 登录", 90),
        ("floorplan 户型", 360),
        ("furniture 图元", 630),
        ("catalog 房间/类型", 900),
        ("devices 设备命令", 1170),
    ]:
        box(d, (x0, 378, x0 + 240, 442), label, fill="#ffffff", outline="#34d399", f=font(19))

    box(d, (60, 530, 1540, 680), "", fill="#fff7ed", outline="#f59e0b")
    d.text((85, 546), "服务层", font=font(24, True), fill="#b45309")
    for label, x0 in [
        ("FloorplanService\n版本 / 校验 / 投影", 90),
        ("CommandService\n能力校验 / 重试 / 审计", 520),
        ("Repository\n数据访问", 950),
        ("SimulatedDeviceAdapter\n设备模拟", 1210),
    ]:
        box(d, (x0, 586, x0 + 300, 656), label, fill="#ffffff", outline="#fbbf24", f=font(18))

    box(d, (60, 740, 900, 930), "", fill="#eff6ff", outline="#3b82f6")
    d.text((85, 754), "数据层：PostgreSQL 16 / SQLite", font=font(23, True), fill="#1d4ed8")
    d.text(
        (85, 800),
        "users · homes · rooms · floorplans\nfurniture_types · furniture · devices\ncommands · device_state_logs",
        font=font(21),
        fill="#1e3a8a",
        spacing=12,
    )

    box(d, (940, 740, 1540, 930), "", fill="#fdf2f8", outline="#db2777")
    d.text((965, 754), "设备适配层", font=font(23, True), fill="#9d174d")
    d.text(
        (965, 800),
        "能力元数据驱动\n模拟执行 + 超时 / 重试\n命令结果与状态广播",
        font=font(21),
        fill="#831843",
        spacing=12,
    )

    for y0, y1 in [(260, 320), (470, 530), (680, 740)]:
        arrow(d, (800, y0), (800, y1))

    img.save(OUT / "architecture.png", quality=95)


def er_diagram():
    img = Image.new("RGB", (1600, 1180), "#ffffff")
    d = ImageDraw.Draw(img)
    d.text((800, 40), "迭代一核心数据表 E-R 图", font=font(36, True), fill="#0f172a", anchor="mm")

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

    # users 1:N homes
    connect([(190, 300), (190, 360)], "1", (200, 320))
    # homes 1:N rooms
    connect([(190, 560), (190, 620)], "1", (200, 580))
    # homes 1:1 floorplans
    connect([(330, 430), (380, 430), (380, 200), (430, 200)], "1", (340, 410))
    # homes 1:N furniture
    connect([(330, 500), (380, 500), (380, 850), (430, 850)], "1:N", (340, 480))
    # rooms 1:N furniture
    connect([(330, 700), (380, 700), (380, 920), (430, 920)], "1:N", (340, 680))
    # furniture_types 1:N furniture
    connect([(610, 650), (610, 710)], "1:N", (620, 675))
    # furniture 1:0..1 devices
    connect([(790, 780), (890, 780), (890, 240), (1000, 240)], "1:1", (900, 300))
    # devices 1:N commands
    connect([(1170, 380), (1170, 440)], "1:N", (1180, 405))
    # devices 1:N state logs (route right)
    connect([(1340, 300), (1390, 300), (1390, 880), (1340, 880)], "1:N", (1350, 290))

    note = (
        "说明：floorplans.data 保存 Home3D 文档（version + objects，厘米）；furniture 为图元投影；"
        "devices 与 commands 支撑设备控制。"
    )
    d.text((60, 1050), note, font=font(19), fill="#334155")
    d.text(
        (60, 1090),
        "所有 home 维度数据在同一次保存事务内同步，删除图元会级联删除对应设备。",
        font=font(19),
        fill="#334155",
    )

    img.save(OUT / "er.png", quality=95)


if __name__ == "__main__":
    architecture()
    er_diagram()
    print("generated", OUT / "architecture.png", OUT / "er.png")

