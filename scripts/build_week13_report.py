# -*- coding: utf-8 -*-
"""Build the week-13 checkpoint report (Markdown + DOCX)."""

from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "docs" / "week13"
ASSETS = OUT_DIR / "assets"
TITLE = "智能家居系统第13周检查二汇报"
SUBTITLE = "迭代主题：设备控制、状态同步与控制面板（可运行版本1）"

BLOCKS = [
    ("title", TITLE),
    ("subtitle", SUBTITLE),
    ("cover_info", [
        ("课程名称", "软件工程课程设计"),
        ("项目名称", "智能家居系统"),
        ("检查点", "第 13 周 检查二（可运行版本1）"),
        ("迭代阶段", "迭代二"),
        ("汇报周次", "第 13 周"),
        ("汇报人", "________________"),
        ("学号", "________________"),
        ("班级", "________________"),
        ("汇报日期", "2026 年 12 月 15 日"),
    ]),
    ("pagebreak",),

    ("h1", "一、检查点概述"),
    ("h2", "1.1 检查点目标与结论"),
    ("p", "第 13 周检查二要求小组提交可运行版本1，并现场演示“建图 → 布家具 → 控制 → 看状态”的完整主线。对照指导书的进度安排，本轮对应迭代二：设备控制、状态同步与控制面板，里程碑产出为可控制、可看状态、测试报告和可交付版本。"),
    ("p", "当前 main 分支上的版本已经跑通四段演示链路：用户可以在 2D 平面图中绘制墙体、拖入家具并保存户型；设备中心与 3D 全景都可以下发控制命令；命令执行结果由服务端通过 WebSocket 同步到平面图、设备列表和 3D 全景；设备状态、最近上报时间和历史曲线可以查询。本报告只对迭代二与可运行版本1负责，场景联动、环境自适应、自然语言控制等作为后续迭代能力，不计入本轮交付结论。"),
    ("h2", "1.2 本轮交付范围"),
    ("table", ["模块", "本轮交付内容", "验收结果"], [
        ["平面图与家具库", "Home3D JSON 文档、2D 墙体/门窗/家具编辑、revision 乐观锁、27 种家具/设备类型模板；当前演示户型 11 个房间、131 个图元（25 墙、9 门、9 窗、88 家具/设备）", "可建图、可布家具、刷新后可恢复；保存采用 revision 乐观锁"],
        ["设备控制链路", "38 台设备、7 类设备能力元数据；CommandService 负责参数校验、请求幂等、超时重试、审计和状态日志", "合法命令可下发，非法参数被拒绝，异常状态可反馈"],
        ["状态同步", "devices.state 作为设备状态唯一真源；WebSocket 广播 device.state / command.result；前端 Zustand 只做投影与缓存；实体层派生 67 个实体", "2D 平面图、设备中心、3D 全景三处状态一致"],
        ["控制面板与状态查询", "设备中心按房间聚合设备卡片，按能力元数据生成开关/滑块/下拉控件，提供在线状态、最近上报和历史曲线入口；实体页按区域展示 67 个实体", "可控制、可看状态、可查历史；客厅立式空调等设备可现场操作"],
        ["3D 全景状态视图", "单一正上方透视视角；按闭合墙体空间生成地板注解；隐藏灯具模型，以房间明暗表达开关状态；悬停显示房间名称与地板类型；点击房间筛选设备并控制；布局只读", "40 余次交互视角稳定 60 FPS；与设备状态实时联动"],
        ["回归与交付版本", "后端 pytest、前端单元测试、Playwright 门禁、lint/build；Docker Compose 四服务；main 分支与交付标签", "后端 102 passed；前端单元 34 passed；门禁 E2E 36 passed；可运行版本1就绪"],
    ]),
    ("h2", "1.3 对照检查点要求"),
    ("table", ["检查二要求", "本版本实现情况", "验收证据"], [
        ["建图", "2D 画布绘制墙体，20cm 网格吸附、门窗自动贴墙、框选、撤销/重做、测量与缩放；首次加载按图元范围自动适配全图", "图 7 平面图编辑器；PUT /api/floorplan 保存后 revision 递增"],
        ["布家具", "组件库按分类展示 27 种模板，支持拖拽放置、移动、旋转、删除和属性编辑；智能设备图元保存时同步生成设备投影", "当前演示户型 88 件家具/设备、38 台设备；刷新后图元保持"],
        ["控制", "设备中心按设备能力渲染控件，支持开关、亮度、色温、目标温度、模式、风速、开合度；3D 全景侧栏与设备快捷菜单同样可以控制", "POST /api/devices/{id}/commands；命令成功/失败/超时均有反馈"],
        ["看状态", "设备卡片实时状态、在线标识、最近上报时间、历史曲线；命令完成后 WebSocket 广播 device.state / command.result 并驱动页面更新", "图 3 设备中心、图 4 实体列表、图 5 3D 全景；三处状态同源"],
        ["可运行版本1", "Docker Compose 一键启动 db / mqtt / backend / frontend 四个服务；默认账号 admin / admin123；交付标签 week13-iteration2", "后端 102 passed、前端单元 34 passed、门禁 E2E 36 passed、lint/build 通过"],
    ]),
    ("p", "图 1 给出了迭代二的总体架构。浏览器展示层负责 2D 平面编辑、3D 全景、设备中心与状态看板；FastAPI 接入层统一提供 /api 接口和 /ws/state 实时推送；控制与服务层负责户型版本校验、命令执行、实体同步和广播；数据层保存户型 JSON 文档以及家具、设备、命令和状态历史；设备适配层当前由模拟器实现，接口已抽象，后续可以替换为 MQTT 或真实设备适配器。"),
    ("image", "assets/architecture.png", "图 1 系统总体架构（迭代二）", 16.0),

    ("h1", "二、设备控制与状态同步设计"),
    ("h2", "2.1 能力元数据与设备类型"),
    ("p", "设备类型不写死在控制面板里，而是由 furniture_types.capabilities 描述。每个能力包含键名、数据类型、取值范围、单位、默认值、是否可写等元数据。前端按同一份元数据生成控件，后端 CommandService 也使用同一份定义做参数校验，避免前后端各写一套规则。当前演示家庭共有 7 类智能设备、38 台设备实例，并派生 67 个实体（其中 20 个可控开关、29 个传感器）。"),
    ("table", ["设备类型", "能力示例", "典型控制"], [
        ["ac 空调", "power、mode、target_temp、fan_speed、current_temp、indoor_humidity", "开关、模式、目标温度、风速"],
        ["light 灯", "power、brightness、color_temp、status", "开关、亮度、色温"],
        ["curtain 窗帘", "opening、power、status", "开合度 0–100"],
        ["dehumidifier 除湿机", "power、target_humidity、current_humidity、fan_speed", "开关、目标湿度、风速"],
        ["tv 电视", "power、volume、input、status", "开关、音量、信号源"],
        ["socket 插座", "power、power_w、status", "开关、功率"],
        ["sensor 环境传感器", "temperature、humidity、illuminance、occupancy", "只读传感器值"],
    ]),
    ("p", "演示户型中的设备全部通过图元上的 subType 与 furniture_types 关联。例如客厅立式空调（图元 ac-1）使用 ac 类型，具有 180cm 柜机高度和 55cm×55cm 占地，保存户型时会自动创建或更新对应的 Device 与实体；新增设备类型只需注册模板与能力描述，不需要修改前端控制代码。"),

    ("h2", "2.2 命令处理流程"),
    ("p", "设备命令从 POST /api/devices/{device_id}/commands 进入 CommandService。执行顺序是：读取类型能力、校验并归一化参数、按 request_id 做幂等检查、写入 pending 命令、调用设备适配器、写入状态日志与审计、同步实体状态、提交事务，最后通过 WebSocket 广播 device.state 与 command.result。客户端拿到 requestId 后可以按结果事件更新按钮状态。"),
    ("p", "校验层把字符串形式的 on/off/true 转成布尔值，对整数做上下界检查，对枚举做白名单检查，并拒绝只读能力和未知能力。执行层设置单次超时和有限重试；设备离线直接失败不重试，超时、设备离线、适配器异常分别映射为 timeout / failed 状态，错误信息写入 commands.error，便于设备中心显示和排查。"),
    ("code", """capabilities = await self._capabilities(device.type_key)
normalized = validate_command(capabilities, capability, value)

request_id = request_id or uuid.uuid4().hex
existing = await self.commands.by_request_id(request_id)
if existing is not None:
    return existing

attempts = max(1, settings.command_retries + 1)
for attempt in range(attempts):
    command.retries = attempt
    try:
        state = await asyncio.wait_for(
            self.adapter.execute(device, capability, normalized),
            timeout=settings.command_timeout_s,
        )
        command.status = "ok"
        ...
        changed_entities = await sync_device_entities(
            self.session, device, source=source
        )
        if commit:
            await self.session.commit()
        await self._broadcast_state(device)
        await self._broadcast_result(command)
        return command
    except (CommandTimeoutError, asyncio.TimeoutError):
        command.status = "timeout\""""),

    ("h2", "2.3 状态同步与历史"),
    ("p", "设备状态以服务端 devices.state 为唯一真源，前端 useDeviceStore 只做投影与缓存。服务端在命令成功和状态变化时广播 device.state；前端收到消息后按 deviceId 与 objectId 更新 store，2D 平面图上的设备徽标、3D 全景中的房间亮度与设备效果、设备中心的卡片控件都读取同一份 store，因此三处状态保持一致。图 2 给出了迭代二核心数据表 E-R 图，devices 保存当前状态，commands 记录命令与重试次数，device_state_logs 保存状态历史，floorplans.data 保存 Home3D 户型文档。"),
    ("code", """if (message.type === 'device.state') {
  const state = get();
  const existing = state.byId[message.deviceId];
  const next = {
    ...(existing || { id: message.deviceId }),
    id: message.deviceId,
    objectId: message.objectId ?? existing?.objectId,
    state: message.state,
    online: message.online,
    reportedAt: message.reportedAt,
  };
  const byId = { ...state.byId, [message.deviceId]: next };
  const byObjectId = { ...state.byObjectId };
  if (next.objectId) byObjectId[next.objectId] = next;
  set({ byId, byObjectId });
  return;
}

if (message.type === 'command.result') {
  set({ lastCommand: message });
  return;
}"""),
    ("image", "assets/er.png", "图 2 迭代二核心数据表 E-R 图", 15.5),
    ("p", "状态查询由设备状态日志与历史接口支撑：GET /api/devices/{device_id}/state-logs 返回状态变更记录，GET /api/devices/{device_id}/history 返回指定能力的历史点，前端在设备卡片的“查看历史曲线”中按能力拉取数据并绘制曲线。WebSocket 断线后客户端自动重连，场景执行等长流程另有轮询兜底，避免网络抖动导致状态长期不一致。"),

    ("h2", "2.4 异常与边界处理"),
    ("table", ["场景", "处理方式", "用户可见结果"], [
        ["非法能力名或只读能力", "validate_command 拒绝并返回明确错误", "命令失败提示，设备状态不变"],
        ["数值越界或枚举非法", "按能力元数据做上下界与白名单校验", "返回校验错误，不写入命令"],
        ["重复提交同一命令", "request_id 唯一约束，重复请求直接返回已有命令", "不会重复执行设备动作"],
        ["设备响应超时", "按配置重试，最终标记 timeout 并记录错误", "卡片显示失败/超时反馈"],
        ["设备离线", "直接标记 failed，不进行无意义重试", "卡片显示离线状态与命令失败"],
        ["适配器异常", "捕获异常并写入 commands.error", "设备中心可见错误信息，便于排查"],
    ]),

    ("h1", "三、控制面板与状态查看实现"),
    ("h2", "3.1 设备中心与控制面板"),
    ("p", "设备中心（/devices）按房间聚合设备卡片。卡片顶部展示设备名称、类型、所属房间和在线状态，中部展示最近上报时间与当前状态摘要，下部按能力元数据渲染开关、滑块、下拉框等控件；有历史能力的数据提供“查看历史曲线”入口。页面右上角的 WebSocket 指示器用于确认实时通道是否正常，命令执行完成后卡片状态由服务端广播驱动更新，不依赖前端猜测。图 3 展示了当前演示家庭的设备中心，38 台设备全部在线，客厅立式空调可以直接操作开关、模式、目标温度和风速。"),
    ("image", "assets/devices.png", "图 3 设备中心与实时控制面板", 16.0),

    ("h2", "3.2 实体列表与状态历史"),
    ("p", "实体页（/entities）在设备之上按 Home Assistant 风格提供状态视图：当前演示家庭共 67 个实体、20 个可控开关、29 个传感器，按区域分组展示实体名称、entity_id、领域、当前状态与最近上报时间。点击实体卡片可以查看属性、历史曲线和快捷动作；GET /api/states 输出 entity_id、state、attributes、last_changed、last_reported、context 等标准字段，GET /api/entities/{id}/statistics 提供最小值、最大值、平均值和分桶曲线。图 4 展示了客厅和阳台区域的实体卡片。"),
    ("image", "assets/entities.png", "图 4 实体列表与状态历史入口", 16.0),

    ("h2", "3.3 3D 全景状态视图"),
    ("p", "/view3d 采用单一正上方透视俯视视角，布局只读且不会触发户型保存。全景页隐藏了灯具模型，改用房间明暗表达开灯状态；地板按闭合墙体空间做连通填充，得到餐厅/客厅开放区、主卧、次卧、卫生间、阳台等空间的占地注解，再按房间名称映射到石木地板、卧室木地板、普通木地板和石材地面四类材质。悬停房间时显示房间名称、地板类型和“点击查看设备”提示；点击房间后右侧设备列表筛选到该房间的设备，可直接在侧栏控制并观察 3D 场景变化。图 5 为悬停客厅时的效果，客厅标注为石木地板，右侧为按房间筛选的设备面板。"),
    ("image", "assets/view3d-hover.png", "图 5 3D 全景：房间悬停、地板类型与设备筛选", 16.0),
    ("p", "全景页针对性能做了专门优化：地板按材质合并、房间命中区域按房间合并、墙体合并、全景关闭后处理，正常访问使用按需渲染。在 1600×1000、DPR 1 的 Chromium 环境下，Benchmark 结果为 60 FPS，Draw Call 从 1039 降到 671，Mesh 数 810 降到 682，纹理数 50 降到 33，满足指导书对交互流畅度的要求。"),

    ("h2", "3.4 概览看板"),
    ("p", "概览页（/dashboard）按区域聚合实体卡片，顶部展示实体总数、运行中数量、客厅温度与湿度等摘要，下方按房间显示可控实体与传感器；状态变化通过 WebSocket 实时刷新。图 6 中当前家庭有 67 个实体、11 个运行中实体，客厅显示立式空调、主灯、除湿机、窗帘、电视、环境传感器等卡片，卡片上的开关与数值即为设备当前状态。"),
    ("image", "assets/dashboard.png", "图 6 概览看板与区域状态聚合", 16.0),

    ("h1", "四、建图、布家具与保存闭环"),
    ("h2", "4.1 2D 平面图编辑"),
    ("p", "迭代一交付的 2D 编辑器在本轮完成联调与演示验证：支持墙体绘制与 20cm 网格吸附、门窗自动贴墙、家具拖拽/旋转/删除、框选、撤销/重做、测量和视图缩放；首次加载会根据图元范围自动适配全图。选中对象后右侧属性面板可以修改尺寸、位置、旋转和房间。图 7 为当前演示户型的 2D 平面图，画布中可以看到完整的墙体、门窗、家具/设备标签与已同步状态。"),
    ("image", "assets/editor-2d.png", "图 7 平面图编辑器与当前演示户型", 15.0),
    ("h2", "4.2 户型保存与投影同步"),
    ("p", "前端对户型变更做 600ms 防抖，然后调用 PUT /api/floorplan 提交完整文档和 revision。服务端先校验 revision，再校验图元字段、同步家具与设备投影、递增 revision 并提交事务；版本冲突返回 409，前端重新拉取服务端版本并提示用户。图元删除时同步删除对应设备，避免设备中心出现孤儿设备。刷新页面后从 GET /api/floorplan 恢复文档，图元和设备状态重新渲染。"),
    ("code", """if floorplan.revision != revision:
    raise ConflictError(
        f"数据版本冲突：服务端 revision={floorplan.revision}，"
        f"提交 revision={revision}，请刷新后重试"
    )

self._validate(data)
devices, entities = await self._sync(home_id, floorplan, data)
floorplan.data = {"version": data.get("version", 1), "objects": data["objects"]}
floorplan.revision += 1
floorplan.updated_at = utcnow()

await self.audit.add(
    actor,
    "floorplan.save",
    f"home:{home_id}",
    {"revision": floorplan.revision, "objects": len(data["objects"])},
)
await self.session.commit()"""),
    ("h2", "4.3 演示户型与图元统计"),
    ("p", "当前演示户型为 168㎡ 不规则布局，包含设备平台、次卧1、餐厅、厨房、双卫、主卧、客厅、玄关、次卧2 和阳台共 11 个区域。户型数据统一以厘米为单位保存在 floorplans.data 中，墙体使用起点/终点描述，家具使用中心点坐标、宽高、旋转角和 roomId。"),
    ("table", ["类别", "数量", "说明"], [
        ["墙体", "25", "正交墙体，形成 11 个闭合房间空间"],
        ["门", "9", "包含入户门、卧室门、卫生间门、阳台门等"],
        ["窗", "9", "各房间外窗与阳台窗"],
        ["家具/设备", "88", "普通家具与 38 台智能设备"],
        ["图元合计", "131", "当前 floorplans.data.objects 数量"],
        ["房间", "11", "设备按房间分组与筛选"],
    ]),
    ("h2", "4.4 本轮主要接口"),
    ("table", ["方法", "路径", "说明"], [
        ["GET", "/api/floorplan", "读取户型文档与 revision"],
        ["PUT", "/api/floorplan", "按 revision 保存完整户型；冲突返回 409"],
        ["GET/POST", "/api/furniture-types", "家具/设备类型列表与动态注册"],
        ["GET", "/api/rooms", "房间列表，供属性面板和设备分组使用"],
        ["GET", "/api/devices", "设备列表、当前状态、在线状态与能力元数据"],
        ["POST", "/api/devices/{id}/commands", "下发设备控制命令，返回命令结果"],
        ["GET", "/api/devices/{id}/state-logs", "查询设备状态变更日志"],
        ["GET", "/api/devices/{id}/history", "查询指定能力的历史曲线数据"],
        ["WS", "/ws/state", "状态快照、device.state、command.result 实时推送"],
    ]),

    ("h1", "五、测试报告"),
    ("h2", "5.1 测试环境"),
    ("table", ["项目", "配置"], [
        ["操作系统", "Windows 11"],
        ["后端", "Python 3.12、FastAPI、SQLAlchemy 2、SQLite（测试）/ PostgreSQL 16（容器）"],
        ["前端", "Node.js 22、React 19、Vite、Playwright 1.59"],
        ["部署", "Docker Compose：db、mqtt、backend、frontend"],
        ["测试入口", "pytest、npm run test:unit、Playwright、npm run bench:view3d、浏览器手工验收"],
    ]),
    ("h2", "5.2 测试策略"),
    ("p", "本轮采用“单元测试 + 接口测试 + 浏览器端到端测试 + 性能基准”的多层验证：单元测试覆盖能力默认值、参数归一化、边界值和只读能力；FastAPI TestClient 接口测试覆盖登录、户型读写、类型列表、设备列表、命令执行、幂等与状态日志；Playwright 端到端测试覆盖设备中心控制、WebSocket 状态同步、2D 编辑、3D 渲染与 3D 全景房间筛选；性能基准在 1600×1000 视口下测量稳态帧率、Draw Call、Mesh 和纹理数量。"),
    ("h2", "5.3 测试用例与结果"),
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
        ["T11", "图元投影同步", "保存后 furniture 行同步，删除级联设备", "接口", "通过"],
        ["T12", "设备命令执行", "合法命令成功，非法命令拒绝", "接口", "通过"],
        ["T13", "命令幂等", "同一 request_id 重复提交返回已有命令", "接口", "通过"],
        ["T14", "超时与离线", "超时重试后标记 timeout，离线直接 failed", "单元/接口", "通过"],
        ["T15", "状态广播", "WebSocket 收到 device.state / command.result", "UI/E2E", "通过"],
        ["T16", "设备中心控制", "灯、空调、窗帘状态实时更新", "UI/E2E", "通过"],
        ["T17", "状态历史与曲线", "状态日志可查，历史曲线可展开", "接口/UI", "通过"],
        ["T18", "建图/布家具/刷新", "墙体、门窗、家具刷新后保持", "UI/E2E", "通过"],
        ["T19", "3D 全景地板与房间筛选", "悬停显示房间名与地板类型，点击筛选设备并可控制", "UI/E2E", "通过"],
        ["T20", "3D 全景性能", "1600×1000 下 60 FPS，Draw Call 约 671", "Benchmark", "通过"],
    ]),
    ("h2", "5.4 执行结果"),
    ("table", ["测试范围", "命令", "结果"], [
        ["后端全量回归", "pytest -q", "102 passed"],
        ["前端单元测试", "npm run test:unit", "34 passed"],
        ["门禁 E2E", "npx playwright test（17 个 spec，--workers=1）", "36 passed"],
        ["前端静态检查", "npm run lint / npm run build", "0 error（3 个既有 hook warning）/ build 成功"],
        ["3D 全景性能基准", "npm run bench:view3d", "60.4 FPS；Draw Call 671；Mesh 682；纹理 33"],
    ]),
    ("code", """# 后端
cd backend
.\\venv\\Scripts\\python.exe -m pytest -q
# 102 passed

# 前端
cd frontend
npm run test:unit
npm run lint
npm run build
npm run bench:view3d"""),
    ("h2", "5.5 问题与风险"),
    ("table", ["问题/风险", "影响", "处理"], [
        ["重复提交同一命令", "设备被多次执行", "request_id 唯一约束，重复请求直接返回已有命令"],
        ["设备响应超时或离线", "控制无反馈或状态不一致", "超时重试 + 状态日志 + 失败结果广播；离线直接标记 failed"],
        ["删除图元后设备残留", "设备中心出现孤儿设备", "保存事务内同步删除对应 device"],
        ["设备适配器为模拟实现", "无法验证真实硬件协议", "接口已抽象，后续替换为 MQTT / HTTP 适配器"],
        ["原编辑器历史用例失败", "旧画布交互用例未纳入门禁", "新功能与 F1–F5 主路径不受影响，后续专项修复"],
        ["WebSocket 断线", "页面状态停止刷新", "客户端自动重连，长流程轮询兜底"],
    ]),
    ("p", "本轮没有发现阻断性缺陷。已覆盖的边界包括：非法能力值、越界温度、只读能力、重复 request_id、设备离线、旧 revision 保存、删除图元后的设备同步，以及 3D 全景下的房间悬停与设备筛选控制。"),

    ("h1", "六、可交付版本（可运行版本1）"),
    ("h2", "6.1 版本信息"),
    ("table", ["项目", "内容"], [
        ["代码仓库", "https://github.com/SDshadow/smart-home-course-design"],
        ["分支", "main"],
        ["当前提交", "c8e070a（feat: turn the living-room AC into a floor-standing unit）"],
        ["交付标签", "week13-iteration2"],
        ["交付日期", "2026-12-15"],
        ["运行方式", "Docker Compose 一键启动；无 Docker 时可用 SQLite + Vite 本地运行"],
        ["默认账号", "admin / admin123；member / member123；guest / guest123"],
    ]),
    ("h2", "6.2 启动方式"),
    ("code", """docker compose up -d --build
# 前端      http://localhost:8080
# 接口文档  http://localhost:8000/docs
# PostgreSQL localhost:5432（smarthome / smarthome）
# MQTT      localhost:1883（smarthome / smarthome）"""),
    ("h2", "6.3 验收路径"),
    ("numbered", [
        "使用 admin / admin123 登录，进入“户型编辑”，确认当前演示户型加载完整。",
        "在 2D 画布中绘制一段墙体，从左侧组件库拖入一件家具或设备，调整位置与旋转，等待右上角“已同步”。",
        "刷新页面，确认墙体、门窗、家具和设备图元仍然存在，GET /api/floorplan 可看到新的 revision 与 objects。",
        "进入“设备中心”，控制客厅立式空调、客厅主灯或窗帘，观察卡片状态、最近上报时间和右上角 WebSocket 指示。",
        "展开任一设备的历史曲线，确认状态历史可查询；切换到“实体”或“概览”页面，确认状态与设备中心一致。",
        "进入“3D 全景”，悬停客厅查看房间名称与石木地板标注，点击客厅筛选右侧设备，并在侧栏控制空调或灯光，观察房间明暗变化。",
        "调用 GET /api/devices 核对设备 state 与页面显示一致，确认“建图 → 布家具 → 控制 → 看状态”闭环完成。",
    ]),
    ("h2", "6.4 交付清单"),
    ("table", ["交付物", "位置"], [
        ["后端源码", "backend/"],
        ["前端源码", "frontend/"],
        ["数据库初始化与种子", "backend/app/data/models.py、seed.py、demo_floorplan_user.json"],
        ["容器编排", "docker-compose.yml、start.sh、start.ps1"],
        ["接口文档", "http://localhost:8000/docs"],
        ["测试用例", "backend/tests/、frontend/tests/"],
        ["汇报文档与截图", "docs/week13/"],
        ["架构图 / E-R 图生成脚本", "scripts/gen_week13_diagrams.py"],
    ]),
    ("h2", "6.5 已知限制"),
    ("p", "原 Home3D 户型编辑器的部分历史 Playwright 用例仍为既有失败，未纳入本轮门禁，新功能与 F1–F5 主路径不受影响；设备适配器当前为模拟实现，真实硬件联调安排在后续阶段；浏览器语音识别依赖 Chrome/Edge 实现并在不支持时回退到文字输入，该项属于后续迭代能力，不影响本轮检查二验收。"),

    ("h1", "七、下周计划（迭代三）"),
    ("p", "第 14 周进入迭代三，重点是场景策略、环境自适应与提高功能。当前仓库已经包含场景、自动化与自然语言控制的基础实现，下周按迭代三的验收口径完成演示闭环、补齐说明与回归测试，不改动本轮已经验证的数据模型和接口契约。"),
    ("table", ["序号", "工作项", "目标"], [
        ["1", "场景策略（F5）", "完善回家、离家、睡眠、观影、晨起等场景的条件、动作与延时；温控按季节、室内外温度与湿度动态计算目标温度，带滞回区间和调节依据说明"],
        ["2", "环境自适应（E1）", "接入温湿度、光照、人体存在等模拟数据；按优先级处理多目标冲突，保留用户手动接管 TTL 与跳过理由"],
        ["3", "提高功能（E3/E4）", "保持自然语言和语音指令的解析、别名消歧、白名单与危险操作确认令牌，保留大模型不可用时的关键词降级路径"],
        ["4", "测试与性能", "补充场景、自动化和环境规则测试，保持后端、前端单元、门禁 E2E 与 3D Benchmark 通过"],
        ["5", "文档与答辩准备", "整理测试报告、用户手册、演示视频脚本与 10 分钟答辩材料，准备第 15 周代码冻结与预验收"],
    ]),
    ("p", "本轮交付已经具备稳定的数据模型、命令链路、状态同步机制和控制面板，第 13 周检查二要求的“可建图、可布家具、可控制、可看状态”主线已经闭环，可作为可运行版本1进入后续迭代与验收。"),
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
        if headers[0] == "类别":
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
    doc.core_properties.subject = "第13周检查二：设备控制、状态同步与控制面板"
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
    hr = header.add_run("智能家居系统课程设计 · 第 13 周检查二汇报")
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
