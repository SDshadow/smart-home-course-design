# -*- coding: utf-8 -*-
"""Build the week-12 iteration-1 report (Markdown + DOCX)."""

from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "docs" / "week12"
ASSETS = OUT_DIR / "assets"
TITLE = "智能家居系统第12周迭代一汇报"
SUBTITLE = "迭代主题：数据层、设备层、家具库与平面图基础"

BLOCKS = [
    ("title", TITLE),
    ("subtitle", SUBTITLE),
    ("cover_info", [
        ("课程名称", "软件工程课程设计"),
        ("项目名称", "智能家居系统"),
        ("迭代阶段", "迭代一"),
        ("汇报周次", "第 12 周"),
        ("汇报人", "________________"),
        ("学号", "________________"),
        ("班级", "________________"),
        ("汇报日期", "2026 年 12 月 8 日"),
    ]),
    ("pagebreak",),

    ("h1", "一、迭代概述"),
    ("h2", "1.1 迭代目标"),
    ("p", "迭代一的目标是打通系统的最小闭环：用户能够登录系统，在 2D 平面图中绘制墙体、放置门窗和家具，将户型保存到服务端；家具中的智能设备能够被识别为设备实例，并接受控制命令、回传状态。围绕这一目标，本轮集中完成数据层、设备层、家具库和平面图基础四个部分。"),
    ("p", "本轮验收以“可建图、可存家具、可看设备状态”为准，不把自动化、MQTT、Home Assistant 实体层、语音助手等后续迭代能力计入本轮范围。当前仓库已经包含后续能力，但本报告只对迭代一范围负责。"),
    ("h2", "1.2 交付范围"),
    ("table", ["模块", "本轮交付内容", "验收标准"], [
        ["数据层", "用户、家庭、房间、户型、家具类型、家具、设备、命令与状态日志共 9 张核心表；SQLAlchemy 2 异步访问；初始化种子数据", "表结构可自动创建，种子数据可重复初始化，户型保存事务一致"],
        ["设备层", "能力元数据、命令校验、命令幂等、超时重试、状态日志、WebSocket 状态广播", "命令可下发，状态可回传，异常可记录，前端可实时看到变化"],
        ["家具库", "27 种家具/设备类型；动态注册接口；组件库分类展示；2D/3D 模型映射", "组件库可拖动放置，未知类型有兜底，新增类型不改前端代码"],
        ["平面图", "Home3D JSON 文档、2D 墙体/门窗/家具编辑、版本号乐观锁、保存与投影同步", "可建图、可保存、刷新后可恢复，冲突时能提示并重新加载"],
    ]),
    ("h2", "1.3 完成情况总览"),
    ("table", ["工作项", "状态", "证据"], [
        ["数据表与初始化", "已完成", "9 张核心表；27 种类型；4 个房间；演示户型 15m×10.5m"],
        ["设备命令链路", "已完成", "CommandService、能力校验、重试、状态日志、WebSocket"],
        ["家具库与模板", "已完成", "7 类智能设备 + 20 类普通家具；组件库截图"],
        ["平面图编辑与保存", "已完成", "2D 编辑器、revision 乐观锁、投影同步、保存后刷新恢复"],
        ["回归测试", "通过", "后端全量 84 passed；本轮相关 14 passed；前端单元 21 passed；E2E 18 passed"],
        ["可交付版本", "已就绪", "Docker Compose 四服务；main 分支；标签 week12-iteration1"],
    ]),
    ("p", "图 1 给出了迭代一的总体架构。浏览器负责 2D 平面编辑和状态展示，FastAPI 接入层提供户型、图元、目录和设备接口，服务层负责版本校验、命令执行与数据投影，数据层保存户型文档与关系数据，设备适配层当前使用模拟器实现，后续可替换为真实 MQTT/HTTP 设备。"),
    ("image", "assets/architecture.png", "图 1 系统总体架构", 16.0),

    ("h1", "二、数据层设计与实现"),
    ("h2", "2.1 技术选型"),
    ("p", "数据层使用 SQLAlchemy 2 的异步 ORM，生产环境连接 PostgreSQL 16，课程演示和自动化测试可使用 SQLite。户型数据以 JSON 文档保存，保留 Home3D 原生的 {version, objects} 结构；需要检索、过滤和建立关联的数据则拆成关系表。这样既避免把整份平面图拆成大量几何表，又能让设备、房间、家具类型保持可查询。"),
    ("h2", "2.2 核心数据表"),
    ("table", ["表名", "作用", "关键字段与约束"], [
        ["users", "登录用户与角色", "id、username(UK)、password_hash、role"],
        ["homes", "家庭空间", "id、owner_id(FK)、name、area_m2"],
        ["rooms", "房间", "id、home_id(FK)、name；home_id + name 唯一"],
        ["floorplans", "Home3D 户型文档", "id、home_id(FK/UK)、revision、data(JSON)"],
        ["furniture_types", "家具/设备类型模板", "key(UK)、capabilities(JSON)、model(JSON)"],
        ["furniture", "户型图元投影", "object_id、room_id、type_key、x/y/rotation"],
        ["devices", "智能设备实例", "furniture_id(FK)、object_id、type_key、state(JSON)"],
        ["commands", "命令记录", "request_id(UK)、capability、value、status、retries"],
        ["device_state_logs", "设备状态历史", "device_id(FK)、capability、value、source、ts"],
    ]),
    ("p", "floorplans.data 是几何的唯一真源，furniture 表是它的检索投影。保存户型时，服务端在同一个事务内更新 JSON 文档、同步 furniture 行，并根据图元上的 subType 创建或更新 device 行；删除图元时同步删除对应设备。这样 2D 编辑器只面对一份文档，而设备中心、房间筛选和统计仍然可以使用关系查询。"),
    ("image", "assets/er.png", "图 2 迭代一核心数据表 E-R 图", 16.0),
    ("h2", "2.3 版本控制与事务一致性"),
    ("p", "户型保存采用 revision 乐观锁。客户端提交时携带读取到的 revision，服务端比对当前值；不一致返回 409，前端重新拉取最新版本并提示用户。这个策略避免了两个浏览器同时编辑时后写覆盖先写，同时不需要引入长事务或锁表。"),
    ("code", """if floorplan.revision != revision:
    raise ConflictError(
        f"数据版本冲突：服务端 revision={floorplan.revision}，"
        f"提交 revision={revision}，请刷新后重试"
    )

self._validate(data)
devices, entities = await self._sync(home_id, floorplan, data)
floorplan.data = {"version": data.get("version", 1), "objects": data["objects"]}
floorplan.revision += 1
await self.session.commit()"""),
    ("p", "初始化数据采用幂等种子：首次启动创建管理员、家庭成员、访客、4 个房间、27 种家具/设备类型和一份演示户型；后续启动只补齐缺失的访客与自动化规则，不覆盖已有户型。演示户型当前为 15m×10.5m，约 158㎡，包含 50 个初始化图元，并同步生成对应的设备投影。"),

    ("h1", "三、设备层设计与实现"),
    ("h2", "3.1 能力元数据"),
    ("p", "设备类型不写死在控制面板里，而是由 furniture_types.capabilities 描述。每个能力包含类型、默认值、是否可写以及取值范围；前端控制面板按元数据生成，服务端命令校验也使用同一份定义，避免前后端各写一套规则。"),
    ("table", ["设备类型", "能力示例", "典型控制"], [
        ["ac 空调", "power、mode、target_temp、fan_speed、current_temp、indoor_humidity", "开关、模式、目标温度、风速"],
        ["light 灯", "power、brightness、color_temp", "开关、亮度、色温"],
        ["curtain 窗帘", "opening、power", "开合度 0–100"],
        ["dehumidifier 除湿机", "power、target_humidity、fan_speed、current_humidity", "开关、目标湿度、风速"],
        ["tv 电视", "power、volume、input", "开关、音量、信号源"],
        ["socket 插座", "power、power_w", "开关、功率"],
        ["sensor 环境传感器", "temperature、humidity、illuminance、occupancy", "只读传感器值"],
    ]),
    ("h2", "3.2 命令链路"),
    ("p", "设备命令从 POST /api/devices/{device_id}/commands 进入 CommandService。执行顺序是：读取类型能力、校验并归一化参数、按 request_id 做幂等检查、写入 pending 命令、调用设备适配器、写入状态日志和审计、提交事务、通过 WebSocket 广播 device.state 与 command.result。客户端拿到 requestId 后可以按结果事件更新按钮状态。"),
    ("p", "校验层把字符串形式的 on/off/true 转成布尔值，对整数做上下界检查，对枚举做白名单检查，并拒绝只读能力和未知能力。执行层设置单次超时和有限重试；超时、设备离线、适配器异常分别映射为 timeout/failed 状态，错误信息写入 commands.error，便于设备中心显示和排查。"),
    ("code", """capabilities = await self._capabilities(device.type_key)
normalized = validate_command(capabilities, capability, value)

existing = await self.commands.by_request_id(request_id)
if existing is not None:
    return existing

for attempt in range(max(1, settings.command_retries + 1)):
    try:
        state = await asyncio.wait_for(
            self.adapter.execute(device, capability, normalized),
            timeout=settings.command_timeout_s,
        )
        ...
    except (CommandTimeoutError, asyncio.TimeoutError):
        command.status = "timeout\""""),
    ("image", "assets/devices.png", "图 3 设备中心与实时状态", 16.0),
    ("p", "设备中心按房间聚合设备卡片，展示在线状态、最近上报时间、能力控件和历史曲线入口。右上角的 WebSocket 指示器用于确认实时通道是否正常；命令执行完成后，卡片状态由服务端广播驱动更新，不依赖前端猜测。"),

    ("h1", "四、家具库与设备类型"),
    ("h2", "4.1 类型模板"),
    ("p", "家具库共 27 种模板，其中 7 种带 capabilities 的是智能设备类型，其余 20 种是普通家具。每个模板包含 key、名称、分类、图标、默认尺寸、颜色、能力描述和可选的 3D 模型参数。2D 画布使用宽高和颜色，3D 视图使用 subType 映射到对应的模型组件。"),
    ("table", ["分类", "数量", "内容"], [
        ["智能设备类型", "7", "空调、灯、窗帘、除湿机、电视、插座、环境传感器"],
        ["普通家具", "20", "沙发、床、餐桌、椅子、衣柜、电视柜、书桌、书架、门、窗、橱柜、冰箱、灶台、水槽、浴缸、马桶、洗手台、淋浴、地毯、绿植"],
    ]),
    ("h2", "4.2 动态注册"),
    ("p", "管理员可以通过 POST /api/furniture-types 注册新类型，只需提交名称、分类、尺寸、颜色和能力描述，不需要修改前端代码。组件库会按 category 分组显示新类型；带 capabilities 的类型会自动出现在设备控制面板中。对于没有专门 3D 模型的类型，FurnitureModel3D 会回退到通用模型，保证不会因为缺少模型而无法放置。组件库与平面图编辑器的界面见图 4。"),
    ("p", "组件库支持搜索、分类切换和拖拽放置。拖拽到画布后，图元会带上类型、尺寸、颜色和房间信息；保存户型时这些字段进入 floorplans.data，同时投影为 furniture 行。"),

    ("h1", "五、平面图基础"),
    ("h2", "5.1 文档模型"),
    ("p", "户型文档保留 Home3D 的结构，几何单位是厘米："),
    ("code", """{
  "version": 1,
  "objects": [
    {"id": "w1", "type": "wall", "start": [0, 0], "end": [1500, 0], "depth": 15},
    {"id": "door-1", "type": "door", "subType": "door", "x": 560, "y": 1050,
     "width": 110, "height": 15, "rotation": 0, "attachedTo": "w3"},
    {"id": "sofa-1", "type": "furniture", "subType": "sofa", "x": 300, "y": 700,
     "width": 300, "height": 100, "rotation": 90, "roomId": 1}
  ]
}"""),
    ("p", "墙体使用起点/终点描述，门窗通过 attachedTo 绑定到墙体，家具使用中心点坐标、宽高、旋转角和 roomId。这样 2D 画布和 3D 视图可以共享同一份数据，2D 上拖动墙体时 3D 中的门窗位置会同步移动。"),
    ("h2", "5.2 2D 编辑能力"),
    ("p", "迭代一的 2D 编辑器支持墙体绘制、20cm 网格吸附、门窗贴墙、家具拖拽/旋转/删除、框选、撤销/重做、测量和视图缩放。首次加载会根据图元范围自动适配全图，避免大户型只显示左上角。选中对象后右侧属性面板可以修改尺寸、位置和房间。"),
    ("image", "assets/editor-2d.png", "图 4 平面图编辑器与组件库", 13.5),
    ("h2", "5.3 保存与投影"),
    ("p", "前端对户型变更做 600ms 防抖，然后调用 PUT /api/floorplan 提交完整文档和 revision。保存成功后服务端返回新 revision；保存失败时区分 409 版本冲突和其他错误：版本冲突自动重新拉取服务端版本，其他错误在画布顶部提示。刷新页面后从 GET /api/floorplan 恢复文档，图元和设备状态重新渲染。"),
    ("table", ["方法", "路径", "说明"], [
        ["GET", "/api/floorplan", "读取户型文档与 revision"],
        ["PUT", "/api/floorplan", "按 revision 保存完整户型；冲突返回 409"],
        ["POST", "/api/furniture", "追加单个图元并同步投影"],
        ["PUT", "/api/furniture/{object_id}", "修改图元几何或子类型"],
        ["DELETE", "/api/furniture/{object_id}", "删除图元并级联删除设备"],
        ["GET/POST", "/api/furniture-types", "家具/设备类型列表与动态注册"],
        ["GET", "/api/rooms", "房间列表，供下拉框和分组使用"],
    ]),

    ("h1", "六、测试报告"),
    ("h2", "6.1 测试环境"),
    ("table", ["项目", "配置"], [
        ["操作系统", "Windows 11"],
        ["后端", "Python 3.12、FastAPI、SQLAlchemy 2、SQLite（测试）/ PostgreSQL 16（容器）"],
        ["前端", "Node.js 22、React 19、Vite、Playwright 1.59"],
        ["部署", "Docker Compose：db、mqtt、backend、frontend"],
        ["测试入口", "pytest、npm run test:unit、Playwright、浏览器手工验收"],
    ]),
    ("h2", "6.2 测试策略"),
    ("p", "本轮采用四层验证：第一层是能力/模型单元测试，覆盖默认状态、类型转换和边界值；第二层是 FastAPI TestClient 接口测试，覆盖登录、户型读取、类型列表、设备列表和实体命令；第三层是浏览器手工验收，覆盖建图、保存、刷新恢复和设备控制；第四层是全量回归，确认新增模块没有破坏既有功能。"),
    ("h2", "6.3 测试用例与结果"),
    ("table", ["编号", "测试项", "预期结果", "方式", "结果"], [
        ["T01", "能力默认状态生成", "只包含可写能力及默认值", "单元", "通过"],
        ["T02", "布尔参数归一化", "on/off/true 转为 true/false", "单元", "通过"],
        ["T03", "整数范围校验", "16–30 合法，越界拒绝", "单元", "通过"],
        ["T04", "枚举白名单", "合法值通过，非法值拒绝", "单元", "通过"],
        ["T05", "只读/未知能力", "拒绝并返回明确错误", "单元", "通过"],
        ["T06", "登录与 JWT", "正确账号返回 token，错误账号拒绝", "接口", "通过"],
        ["T07", "读取户型", "返回 revision 和 objects", "接口", "通过"],
        ["T08", "保存户型", "revision 递增，图元保存成功", "接口", "通过"],
        ["T09", "版本冲突", "旧 revision 返回 409，前端重新加载", "接口/UI", "通过"],
        ["T10", "家具类型列表", "27 种类型，7 种带 capabilities", "接口", "通过"],
        ["T11", "动态注册类型", "组件库出现新类型，无需改前端", "UI", "通过"],
        ["T12", "图元投影", "保存后 furniture 行同步，删除级联设备", "接口", "通过"],
        ["T13", "设备命令", "合法命令成功，非法命令拒绝", "接口", "通过"],
        ["T14", "状态广播", "WebSocket 收到 device.state / command.result", "UI", "通过"],
        ["T15", "建图/保存/刷新", "墙体、门窗、家具刷新后保持", "UI", "通过"],
        ["T16", "设备中心控制", "灯/空调/窗帘状态实时更新", "UI", "通过"],
    ]),
    ("h2", "6.4 执行结果"),
    ("table", ["测试范围", "命令", "结果"], [
        ["本轮相关后端测试", "pytest tests/test_api.py tests/test_capabilities.py tests/test_entities.py -q", "14 passed"],
        ["后端全量回归", "pytest -q", "84 passed"],
        ["前端单元测试", "npm run test:unit", "21 passed"],
        ["新功能 E2E", "npx playwright test（10 个 spec）", "18 passed"],
        ["前端静态检查", "npm run lint / npm run build", "0 error / build 成功"],
    ]),
    ("code", """# 后端
cd backend
.\\.venv\\Scripts\\python.exe -m pytest -q
# 84 passed

# 前端
cd frontend
npm run test:unit
npm run lint
npm run build"""),
    ("h2", "6.5 问题与风险"),
    ("table", ["问题/风险", "影响", "处理"], [
        ["同时编辑导致后写覆盖", "户型数据丢失", "revision 乐观锁；冲突返回 409，前端重新拉取"],
        ["重复提交同一命令", "设备被执行多次", "request_id 唯一约束；重复请求直接返回已有命令"],
        ["删除图元后设备残留", "设备中心出现孤儿设备", "保存事务内同步删除对应 device"],
        ["设备适配器为模拟实现", "无法验证真实硬件协议", "接口已抽象，后续替换为 MQTT/HTTP 适配器"],
        ["大户型初始视图不全", "用户误以为图元丢失", "2D 首次加载按图元范围自动适配"],
    ]),
    ("p", "本轮没有发现阻断性缺陷。已覆盖的边界包括：非法能力值、越界温度、只读能力、重复 request_id、旧 revision 保存和删除图元后的设备同步。设备层当前以模拟适配器交付，真实硬件联调安排在后续迭代。"),

    ("h1", "七、可交付版本"),
    ("h2", "7.1 版本信息"),
    ("table", ["项目", "内容"], [
        ["代码仓库", "https://github.com/SDshadow/smart-home-course-design"],
        ["分支", "main"],
        ["交付标签", "week12-iteration1"],
        ["交付日期", "2026-12-08"],
        ["运行方式", "Docker Compose 一键启动"],
        ["默认账号", "admin / admin123；member / member123；guest / guest123"],
    ]),
    ("h2", "7.2 启动方式"),
    ("code", """docker compose up -d --build
# 前端      http://localhost:8080
# 接口文档  http://localhost:8000/docs
# PostgreSQL localhost:5432（smarthome / smarthome）"""),
    ("h2", "7.3 验收路径"),
    ("numbered", [
        "使用 admin / admin123 登录，进入“户型编辑”。",
        "在 2D 画布中绘制一段墙体，确认 20cm 吸附和尺寸提示正常。",
        "从左侧组件库切换到“家具”，拖入沙发、餐桌或灯，调整位置与旋转。",
        "等待右上角“已同步”，刷新页面，确认墙体、门窗和家具仍然存在。",
        "进入“设备中心”，控制客厅主灯或空调，观察卡片状态和 WebSocket 指示。",
        "调用 GET /api/floorplan 检查 revision 与 objects，确认保存链路。",
    ]),
    ("h2", "7.4 交付清单"),
    ("table", ["交付物", "位置"], [
        ["后端源码", "backend/"],
        ["前端源码", "frontend/"],
        ["数据库初始化与种子", "backend/app/data/models.py、seed.py"],
        ["容器编排", "docker-compose.yml"],
        ["接口文档", "http://localhost:8000/docs"],
        ["测试用例", "backend/tests/、frontend/tests/"],
        ["汇报文档", "docs/week12/"],
    ]),

    ("h1", "八、下周计划"),
    ("p", "迭代二将在本轮“可建图、可存家具、可控制设备”的基础上，补齐设备接入与自动化能力。重点是把设备状态从模拟器扩展到 MQTT，并引入 Home Assistant 风格的实体层，为后续场景联动和看板提供统一数据模型。"),
    ("table", ["序号", "工作项", "目标"], [
        ["1", "实体层", "Device 之上派生 climate/light/sensor 等实体，统一状态与属性"],
        ["2", "MQTT 接入", "发布/订阅状态与命令主题，外部客户端可控制设备"],
        ["3", "自动化引擎", "Trigger / Condition / Action 与执行 trace"],
        ["4", "可视化看板", "按房间聚合实体卡片和快捷场景"],
        ["5", "回归与文档", "补充接口测试、E2E 与部署说明"],
    ]),
    ("p", "本轮交付已经具备稳定的数据模型和编辑闭环，后续迭代可以在不改动平面图文档结构的前提下扩展设备协议和自动化能力。"),
]


def set_cell_bg(cell, color):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), color)
    tc_pr.append(shd)


def set_run_font(run, cn="宋体", en="Times New Roman", size=12, bold=False, color=None):
    run.font.name = en
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), cn)
    run.font.size = Pt(size)
    run.bold = bold
    if color:
        run.font.color.rgb = RGBColor(*color)


def add_page_number(paragraph):
    run = paragraph.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_end)


def table_widths(headers):
    count = len(headers)
    if count == 2:
        return [4.0, 11.0]
    if count == 3:
        if headers[0] == "分类":
            return [3.0, 2.2, 9.8]
        if headers[0] == "表名":
            return [3.6, 4.4, 7.0]
        return [3.3, 6.7, 5.0]
    if count == 4:
        return [2.8, 3.2, 4.6, 4.4]
    if count == 5:
        return [1.2, 3.8, 4.8, 2.2, 2.0]
    return [15.0 / count] * count


def build_docx():
    doc = Document()
    doc.core_properties.title = TITLE
    doc.core_properties.subject = "第12周迭代一：数据层、设备层、家具库与平面图基础"
    doc.core_properties.author = "智能家居课程设计"
    section = doc.sections[0]
    section.page_height = Cm(29.7)
    section.page_width = Cm(21)
    section.top_margin = Cm(2.54)
    section.bottom_margin = Cm(2.54)
    section.left_margin = Cm(3.0)
    section.right_margin = Cm(3.0)

    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    style.font.size = Pt(12)

    header = section.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hr = header.add_run("智能家居系统课程设计 · 第 12 周迭代一汇报")
    set_run_font(hr, size=9, color=(0x66, 0x66, 0x66))

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_page_number(footer)

    for block in BLOCKS:
        kind = block[0]

        if kind == "title":
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(70)
            p.paragraph_format.space_after = Pt(12)
            r = p.add_run(block[1])
            set_run_font(r, cn="黑体", size=24, bold=True)

        elif kind == "subtitle":
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_after = Pt(50)
            r = p.add_run(block[1])
            set_run_font(r, cn="楷体", size=15, color=(0x44, 0x44, 0x44))

        elif kind == "cover_info":
            table = doc.add_table(rows=0, cols=2)
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            table.autofit = False
            for key, value in block[1]:
                row = table.add_row()
                row.cells[0].width = Cm(4.0)
                row.cells[1].width = Cm(8.0)
                p0 = row.cells[0].paragraphs[0]
                p0.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                r0 = p0.add_run(key + "：")
                set_run_font(r0, cn="黑体", size=12)
                p1 = row.cells[1].paragraphs[0]
                p1.alignment = WD_ALIGN_PARAGRAPH.LEFT
                r1 = p1.add_run(value)
                set_run_font(r1, size=12)

        elif kind == "pagebreak":
            doc.add_page_break()

        elif kind == "h1":
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(18)
            p.paragraph_format.space_after = Pt(12)
            r = p.add_run(block[1])
            set_run_font(r, cn="黑体", size=16, bold=True)
            p.paragraph_format.keep_with_next = True

        elif kind == "h2":
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(10)
            p.paragraph_format.space_after = Pt(4)
            r = p.add_run(block[1])
            set_run_font(r, cn="黑体", size=13, bold=True)
            p.paragraph_format.keep_with_next = True

        elif kind == "p":
            p = doc.add_paragraph()
            p.paragraph_format.first_line_indent = Pt(24)
            p.paragraph_format.line_spacing = 1.5
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            r = p.add_run(block[1])
            set_run_font(r, size=12)

        elif kind == "bullet":
            p = doc.add_paragraph(style="List Bullet")
            p.paragraph_format.line_spacing = 1.5
            r = p.add_run(block[1])
            set_run_font(r, size=12)

        elif kind == "numbered":
            for index, text in enumerate(block[1], start=1):
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Cm(0.8)
                p.paragraph_format.first_line_indent = Cm(-0.4)
                p.paragraph_format.line_spacing = 1.5
                r = p.add_run(f"{index}. {text}")
                set_run_font(r, size=12)

        elif kind == "table":
            headers, rows = block[1], block[2]
            widths = table_widths(headers)
            table = doc.add_table(rows=1, cols=len(headers))
            table.style = "Table Grid"
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            table.autofit = False
            layout = OxmlElement("w:tblLayout")
            layout.set(qn("w:type"), "fixed")
            table._tbl.tblPr.append(layout)
            for idx, width in enumerate(widths):
                table.columns[idx].width = Cm(width)
            header_row = table.rows[0]
            header_tr = header_row._tr.get_or_add_trPr()
            header_tr.append(OxmlElement("w:tblHeader"))
            header_tr.append(OxmlElement("w:cantSplit"))
            for idx, text in enumerate(headers):
                cell = header_row.cells[idx]
                cell.width = Cm(widths[idx])
                set_cell_bg(cell, "D9E2F3")
                p = cell.paragraphs[0]
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_before = Pt(1)
                p.paragraph_format.space_after = Pt(1)
                r = p.add_run(text)
                set_run_font(r, cn="黑体", size=10.5, bold=True)
            for row in rows:
                new_row = table.add_row()
                tr_pr = new_row._tr.get_or_add_trPr()
                tr_pr.append(OxmlElement("w:cantSplit"))
                cells = new_row.cells
                for idx, text in enumerate(row):
                    cells[idx].width = Cm(widths[idx])
                    p = cells[idx].paragraphs[0]
                    p.paragraph_format.line_spacing = 1.15
                    p.paragraph_format.space_before = Pt(1)
                    p.paragraph_format.space_after = Pt(1)
                    r = p.add_run(str(text))
                    set_run_font(r, size=10.5)
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(6)

        elif kind == "image":
            path = OUT_DIR / block[1]
            width = block[3] if len(block) > 3 else 16.0
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.keep_with_next = True
            p.add_run().add_picture(str(path), width=Cm(width))
            cap = doc.add_paragraph()
            cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            cap.paragraph_format.space_after = Pt(10)
            r = cap.add_run(block[2])
            set_run_font(r, cn="宋体", size=10.5, color=(0x55, 0x55, 0x55))

        elif kind == "code":
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.4)
            p.paragraph_format.right_indent = Cm(0.4)
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(6)
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.keep_together = True
            p_pr = p._p.get_or_add_pPr()
            shd = OxmlElement("w:shd")
            shd.set(qn("w:fill"), "F1F5F9")
            p_pr.append(shd)
            lines = block[1].split("\n")
            for idx, line in enumerate(lines):
                r = p.add_run(line)
                set_run_font(r, cn="等线", en="Consolas", size=9, color=(0x1f, 0x29, 0x37))
                if idx < len(lines) - 1:
                    r.add_break()

    out = OUT_DIR / f"{TITLE}.docx"
    doc.save(out)
    return out


def md_table(headers, rows):
    lines = ["| " + " | ".join(headers) + " |"]
    lines.append("|" + "|".join(["---"] * len(headers)) + "|")
    for row in rows:
        lines.append("| " + " | ".join(str(cell).replace("|", "\\|") for cell in row) + " |")
    return "\n".join(lines)


def build_md():
    lines = []
    for block in BLOCKS:
        kind = block[0]
        if kind == "title":
            lines.append(f"# {block[1]}\n")
        elif kind == "subtitle":
            lines.append(f"**{block[1]}**\n")
        elif kind == "cover_info":
            for key, value in block[1]:
                lines.append(f"- **{key}**：{value}")
            lines.append("")
        elif kind == "h1":
            lines.append(f"\n## {block[1]}\n")
        elif kind == "h2":
            lines.append(f"\n### {block[1]}\n")
        elif kind == "p":
            lines.append(block[1] + "\n")
        elif kind == "numbered":
            for idx, text in enumerate(block[1], start=1):
                lines.append(f"{idx}. {text}")
            lines.append("")
        elif kind == "table":
            lines.append(md_table(block[1], block[2]) + "\n")
        elif kind == "image":
            lines.append(f"![{block[2]}]({block[1]})\n\n*{block[2]}*\n")
        elif kind == "code":
            lines.append("```text\n" + block[1] + "\n```\n")
        elif kind == "pagebreak":
            lines.append("\n---\n")
    out = OUT_DIR / f"{TITLE}.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


if __name__ == "__main__":
    print("docx:", build_docx())
    print("md:", build_md())





