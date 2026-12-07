# Smart Home · 智能家居系统

面向单个家庭的智能家居 Web 系统：在浏览器里完成 **建图 → 布家具 → 设备控制 → 状态查询 → 一键场景** 的完整闭环。

- 前端：React 19 + Vite + Three.js + react-three-fiber + Zustand（基于开源项目 **Home3D** 二次开发）
- 后端：FastAPI + SQLAlchemy 2（async）+ PostgreSQL
- 实时：WebSocket（断线自动重连，场景执行有轮询兜底）
- 部署：Docker Compose 一键启动；无 Docker 时可用 SQLite + Vite 本地跑通

---

## 1. 功能范围

### 必做（F1 ~ F5）

| 编号 | 功能 | 实现位置 |
|---|---|---|
| F1 | 家居物品管理：增删改查、按房间/类别筛选、关键字搜索、JSON/CSV 批量导入导出 | `frontend` 设备页（筛选/导出/导入）+ 侧边栏；`backend/app/api/routes/furniture.py`；`furniture` 投影表 |
| F2 | 常用家具库：27 类类型模板、差异化能力、**每类一张 SVG 示意图**（`frontend/public/thumbs/*.svg`）、新增类型不改前端 | `furniture_types` 表 + `Sidebar` 动态目录 + `capabilities` 驱动控制面板 |
| F3 | 平面图绘制与布放：墙体、吸附、拖拽/旋转/删除、持久化 | Home3D 编辑器 + `PUT /api/floorplan` 版本化保存 |
| F4 | 设备控制与状态查询：开关/亮度/温度/模式、三处状态一致、历史曲线、成功/失败/超时反馈 | 设备模拟器 + 命令链路（requestId 幂等、8s 超时）+ WebSocket + `devices` 页 |
| F5 | 一键控制策略：回家/离家/睡眠/观影/晨起、条件+动作集+延时、温控按季节/室内外温度/湿度动态计算、1℃ 滞回、过程反馈与依据说明 | `strategy/comfort.py`、`strategy/planner.py`、`strategy/scene_service.py` |

### 选做（E1 / E3）

- **E1 环境感知与自适应**：模拟温度、湿度、光照、人体存在；人体用「停留状态机」（有人 20~60 分钟、离开 3~12 分钟）而不是每 tick 随机；高湿自动除湿、光线不足且有人自动开灯、**连续无人 10 分钟自动关灯/空调/电视**；规则带优先级、冷却时间，冲突按「房间 + 设备组」仲裁；用户手动操作后自动策略进入 **接管 TTL**（默认 30 分钟）让位；每次自动决策落审计（`GET /api/automations/decisions`，环境页可见「最近的自动决策」）。
- **E3 自然语言控制**：`把客厅空调调到26度` → `{room, type, capability, value}` 四元组；没点名设备时按能力反推类型（温度→空调、亮度→灯），「调暗一点/调亮一点」映射到亮度；大模型可选（环境变量配置 OpenAI 兼容接口），不可用时自动降级为关键词解析；多设备/含糊指令/危险操作（关插座）需要二次确认。

---

## 2. 快速开始

### 方式 A：Docker Compose（推荐）

前置：Docker Desktop 已启动。

```bash
docker compose up -d --build
```

- 前端：http://localhost:8080
- 接口文档：http://localhost:8000/docs
- PostgreSQL：`localhost:5432`（smarthome / smarthome）

停止：`docker compose down`；清空数据：`docker compose down -v`。

> 如果 `docker.io` 拉取超时（国内网络常见），可先用镜像源拉取再打回官方 tag：
>
> ```bash
> docker pull docker.m.daocloud.io/library/postgres:16-alpine
> docker tag docker.m.daocloud.io/library/postgres:16-alpine postgres:16-alpine
> # 同理处理 python:3.12-slim / node:22-alpine / nginx:1.27-alpine
> ```
>
> 镜像就绪后 `docker compose up -d --build` 不会再去 Docker Hub 拉取。

### 方式 B：本机开发（无 Docker 也能跑）

```powershell
.\start.ps1            # 自动检测 Docker；不可用时走 SQLite + Vite
# 或强制本地模式
.\start.ps1 -Local
```

- 前端：http://localhost:5173
- 后端：http://localhost:8000

也可以手动启动：

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\uvicorn app.main:app --reload

cd frontend
npm install
npm run dev
```

演示账号：

| 账号 | 密码 | 角色 |
|---|---|---|
| `admin` | `admin123` | 家庭管理员 |
| `member` | `member123` | 普通成员 |

> 本地默认数据库为 `backend/smart_home.db`（SQLite，连接时自动设置 `journal_mode=WAL`、`synchronous=NORMAL`、`busy_timeout=5000`，见 `backend/app/data/db.py`）；容器通过 `DATABASE_URL` 使用 PostgreSQL。首次启动会自动建表并写入演示家庭：4 个房间、8m×6m 户型、37 件家具、13 台设备、5 个场景和 4 条自动规则。

---

## 3. 目录结构

```
smart-home/
├── frontend/                 # Home3D fork + 智能家居应用层
│   ├── src/
│   │   ├── api/              # client / endpoints / WebSocket
│   │   ├── components/       # canvas、layout、devices
│   │   ├── engine/           # Home3D 约束/碰撞/依赖引擎（保留）
│   │   ├── hooks/            # 户型持久化适配器
│   │   ├── pages/            # Login / Editor / Devices / Scenes / Environment / Settings
│   │   └── store/            # design / UI / auth / device / catalog / floorplan
│   ├── Dockerfile
│   └── nginx.conf
├── backend/
│   ├── app/
│   │   ├── api/              # 展示层：路由、鉴权、DTO
│   │   ├── strategy/         # 策略层：温控、场景计划、自动化、NL
│   │   ├── control/          # 控制层：命令链路、执行器、户型服务
│   │   ├── device/           # 设备层：能力校验、适配器、模拟器
│   │   ├── data/             # 数据层：模型、Repository、种子数据
│   │   └── core/             # 配置、安全、WebSocket、异常
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt
├── docs/                     # 设计文档与上游来源说明
├── sql/                      # 数据库说明
├── docker-compose.yml
├── start.ps1 / start.sh
└── README.md
```

---

## 4. 架构与关键设计

### 4.1 五层架构

```mermaid
flowchart LR
    UI[展示层<br/>React / Home3D / 设备面板] --> ST[策略层<br/>温控 / 场景 / 自动化 / NL]
    ST --> CT[控制层<br/>校验 / 编排 / 重试 / 广播]
    CT --> DV[设备层<br/>能力 / 适配器 / 模拟器]
    UI -. 接口 .-> DATA[数据层<br/>Repository / PostgreSQL]
    ST -. 接口 .-> DATA
    CT -. 接口 .-> DATA
    DV -. 接口 .-> DATA
```

- 依赖方向单向：展示 → 策略 → 控制 → 设备；数据层以 Repository 接口被各层依赖。
- 策略层只回答“该做什么”（如计算目标温度），控制层回答“怎么可靠做到”，设备层回答“能不能做”。
- 详细说明见 `docs/ARCHITECTURE.md`。

### 4.2 设备建模：类型—能力—状态

`furniture_types.capabilities` 描述一类设备能做什么，例如空调：

```json
{
  "power":       {"type": "bool", "label": "开关", "writable": true, "default": false},
  "mode":        {"type": "enum", "label": "模式", "values": ["cool", "heat", "fan", "auto", "dry"], "writable": true},
  "target_temp": {"type": "int", "label": "目标温度", "min": 16, "max": 30, "unit": "℃", "writable": true},
  "current_temp":{"type": "float", "label": "室内温度", "unit": "℃", "writable": false}
}
```

- 前端控制面板完全由能力元数据生成。
- 新增设备类型只需注册一条 `furniture_types` 记录（页面「设置 → 注册新的设备类型」可直接演示），3D 使用通用模型兜底。
- 设备状态以服务端为唯一数据源，WebSocket 推送投影到平面图、设备列表、控制面板。

### 4.3 命令链路

```
POST /api/devices/{id}/commands
  → 能力元数据校验（类型/范围/枚举/只读）
  → commands 表落库 pending
  → 设备适配器执行（模拟延迟 50~200ms，可注入故障）
  → 状态写回 devices + state_logs
  → WebSocket 广播 device.state / command.result
  → 超时 3s、重试 2 次，返回 ok / failed / timeout
```

用户手动命令会写入 `device_overrides`，自动规则在 TTL 内让位，避免“自动策略把手动操作顶回去”。

### 4.4 温控模型（F5 区分点）

- 季节：室外 ≥26℃ 或 6~9 月为夏；≤5℃ 或 12~2 月为冬；否则过渡季。
- 舒适区间：夏 24~28℃，冬 18~22℃；过渡季室外 16~26℃ 优先自然通风。
- 目标温度 = 区间基准 + 湿度修正，并 clamp 回舒适区间。
- 滞回：室内 ≥ 目标+0.5℃ 才制冷，≤ 目标-0.5℃ 才停止，避免阈值附近反复启停。
- 每次执行给出依据，例如：
  > 当前室温 31.2℃、湿度 66%、室外 34℃，按夏季温控策略（舒适区间 24~28℃）设定目标温度 27℃；室温高于目标 0.5℃ 缓冲带，启动制冷。

所有系数存于 `app_settings.comfort`，页面「设置」可修改并立即生效。

### 4.5 场景执行

场景由 `actions[]` 描述，`target` 支持 `{room, type}`、`{type}` 或 `{deviceId}`；`value: "auto"` 表示由温控模型计算；`delay_ms` 控制动作间隔（上限 60 秒）。场景还可以带 `condition`（`{all:[{sensor,op,value}]}`），不满足时直接跳过并说明原因，例如「仅当温度低于 26℃ 时执行」。内置回家、离家、睡眠、观影、晨起 5 个场景；执行时逐条下发，通过 `scene.progress` 推送步骤、状态与解释；前端同时轮询 `/api/scenes/runs/{id}` 兜底，WS 断线也能看到最终结果。

### 4.6 3D 渲染

- `frontend/src/components/canvas/FurnitureModels3D.jsx` 维护“家具类型 → 3D 模型”注册表，未知类型自动落到通用模型。
- 沙发、床、衣柜、电视/电视柜、书桌、书架、橱柜、冰箱、灶台、水槽、卫浴、绿植、空调、吊灯、窗帘、除湿机、加湿器、插座、传感器均有独立模型。
- 空调、灯、窗帘、除湿机等设备叠加实时状态效果（出风面板、点光源、开合度、状态灯）。
- 默认开启「透视墙体」，便于查看室内家具；可在底部工具栏关闭。
- 3D 中支持拖拽家具、拖拽墙体并联动门窗，与 2D 共用同一份 store。

---

## 5. 主要接口

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/auth/login` | 登录，返回 JWT |
| GET/PUT | `/api/floorplan` | 读取/保存户型（Home3D JSON，厘米单位，revision 乐观锁） |
| GET | `/api/rooms` | 房间列表 |
| GET/POST | `/api/furniture-types` | 家具/设备类型库、注册新类型 |
| GET/POST | `/api/furniture` | 家具列表（房间/类别/关键字筛选）、新增图元 |
| PUT/DELETE | `/api/furniture/{objectId}` | 修改/删除图元并同步投影 |
| GET | `/api/furniture/export?format=json\|csv` | 导出家居物品（CSV 带 BOM，Excel 可直接打开） |
| POST | `/api/furniture/import` | 批量导入（`mode=merge\|replace`，逐项校验，最多 500 项） |
| GET | `/api/devices` | 设备列表 + 能力 + 状态 |
| POST | `/api/devices/{id}/commands` | 下发控制命令 |
| GET | `/api/devices/{id}/state-logs` | 状态日志 |
| GET | `/api/devices/{id}/history?capability=` | 能力历史曲线 |
| GET/POST | `/api/scenes`、`/api/scenes/{id}/run` | 场景列表（含 `condition`）、执行 |
| GET | `/api/env/latest`、`/api/env/history` | 环境数据 |
| POST | `/api/env/simulate` | 注入环境（演示 E1） |
| GET/PUT | `/api/automations` | 自动规则与开关 |
| GET | `/api/automations/decisions` | 最近的自动决策（哪条规则、为什么执行/跳过） |
| GET/PUT | `/api/settings` | 温控/环境配置，热更新 |
| POST | `/api/nl/parse`、`/api/nl/execute` | 自然语言解析/执行 |
| WS | `/ws/state?token=` | 设备状态、环境、场景进度推送 |

完整 Schema 见 `http://localhost:8000/docs`。

---

## 6. 演示路径（答辩 3~5 分钟）

1. 登录 → 「户型编辑」：拖墙、放一台空调/灯/窗帘，拖动后右上角显示「已同步」。
2. 切到 3D：同一份数据实时投影；默认「透视墙体」可查看室内家具，点击可取消透视。
3. 「设备中心」：开关灯、调亮度/目标温度，观察状态与最近上报时间变化；点击「查看历史曲线」。
4. 自然语言输入“把客厅空调调到26度”，展示解析结果与执行。
5. 「场景」执行“回家模式”，展示逐步骤进度与温控依据；再演示“观影模式”“晨起模式”。
6. 「环境」注入湿度 80%，等待高湿自动除湿规则触发，页面下方「最近的自动决策」出现记录；再手动关掉除湿机，说明接管让位。把人体存在切成「无人」后可以说明「连续无人 10 分钟自动关灯/空调/电视」。
7. 「设置」修改夏季舒适区间 → 立即生效；注册一个“加湿器”类型 → 侧边栏自动出现，无需改前端代码。

---

## 7. 测试

```bash
cd backend
.venv\Scripts\pytest -q
```

- `tests/test_comfort.py`：夏/冬/过渡季、湿度修正、滞回边界
- `tests/test_capabilities.py`：能力校验（类型、范围、只读）
- `tests/test_nl.py`：关键词降级解析、能力反推类型、模糊指令确认
- `tests/test_scene_strategy.py`：场景温控计划、延时限幅、场景条件判定、入参校验
- `tests/test_furniture_io.py`：导出结构、CSV 表头、导入校验与落库
- `tests/test_automation.py`：冲突分组、连续无人时长

当前共 **31** 个后端用例，`31 passed`。

非功能指标（实测，明细见 [`docs/05-性能测试报告.md`](docs/05-性能测试报告.md)）：

| 指标 | 要求 | 实测 |
| --- | --- | --- |
| 命令端到端 | ≤ 1 s | p50 184 ms / p95 266 ms / max 308 ms（40 次采样） |
| 首屏可用（生产构建） | ≤ 3 s | 218 ms（1366×768） |
| 50 件家具帧率 | ≥ 30 FPS | 3D 52 FPS（拖拽 48 FPS）/ 2D 163 FPS |

复现脚本：`tools/perf/measure_commands.py`（命令延迟）与 `tools/perf/measure_ui.cjs`（首屏 + 帧率，需本机 Chrome）。

前端保留 Home3D 原有 Playwright 用例；改造后建议按 `frontend/tests/` 逐步补齐登录、持久化与设备控制流程。

---

## 8. 交付文档

| 文档 | 内容 |
| --- | --- |
| [`docs/01-可行性分析报告.md`](docs/01-可行性分析报告.md) | 选题、同类产品对比、技术/经济/时间可行性、风险对策 |
| [`docs/02-需求规格说明书.md`](docs/02-需求规格说明书.md) | 角色、用例、FR/NFR 编号与验收标准 |
| [`docs/03-概要设计说明书.md`](docs/03-概要设计说明书.md) | 五层架构、模块划分、关键时序、部署视图 |
| [`docs/04-详细设计说明书.md`](docs/04-详细设计说明书.md) | 表结构、34 个接口、算法伪代码、前端状态设计 |
| [`docs/05-性能测试报告.md`](docs/05-性能测试报告.md) | 非功能指标实测与复现方法 |
| [`docs/06-测试报告.md`](docs/06-测试报告.md) | 用例清单、缺陷记录、测试结论 |
| [`docs/07-用户手册.md`](docs/07-用户手册.md) | 安装、启动、操作路径、常见问题 |
| [`docs/08-答辩提纲与演示脚本.md`](docs/08-答辩提纲与演示脚本.md) | 10 分钟汇报结构、7 分钟演示脚本、问答准备 |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | 分层依赖与关键机制说明 |

演示视频与答辩 PPT 需按 `08` 的脚本自行录制/制作。

---

## 8. 上游来源与许可

本项目前端基于 [`lohith9/Home_View`](https://github.com/lohith9/Home_View)（Home3D）二次开发，锁定 commit `392bb92cbb5cf13a673795193aadb5e9c62b5bfe`。

- 上游仓库当前未包含 LICENSE 文件。课程作业中保留原项目名称与来源说明，仅用于学习与课程设计，不主张对上游引擎的原创性。
- 具体改造点与来源声明见 `docs/UPSTREAM.md`；如需商用或再分发，请先联系上游作者确认许可。
