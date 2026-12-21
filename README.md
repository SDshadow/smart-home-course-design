# Smart Home · 智能家居系统

面向单个家庭的智能家居 Web 系统：在浏览器里完成 **建图 → 布家具 → 设备控制 → 状态查询 → 一键场景** 的完整闭环。

- 前端：React 19 + Vite + Three.js + react-three-fiber + Zustand（基于开源项目 **Home3D** 二次开发）
- 后端：FastAPI + SQLAlchemy 2（async）+ PostgreSQL
- 实时：WebSocket（断线自动重连，场景执行有轮询兜底）
- 设备接入：实体模型（Area → Device → Entity）+ MQTT 桥 + 模拟器
- 部署：Docker Compose 一键启动（PostgreSQL + Mosquitto + 后端 + Nginx 前端）；无 Docker 时可用 SQLite + Vite 本地跑通

---

## 1. 功能范围

### 必做（F1 ~ F5）

| 编号 | 功能 | 实现位置 |
|---|---|---|
| F1 | 家居物品管理：增删改查、按房间/类别筛选、关键字搜索、JSON 导入导出 | `frontend` 侧边栏/属性面板；`backend/app/api/routes/furniture.py`；`furniture` 投影表 |
| F2 | 常用家具库：类型模板、差异化能力、图标、新增类型不改前端 | `furniture_types` 表 + `Sidebar` 动态目录 + 能力驱动控制面板 |
| F3 | 平面图绘制与布放：墙体、吸附、拖拽/旋转/删除、持久化 | Home3D 编辑器 + `PUT /api/floorplan` 版本化保存 |
| F4 | 设备控制与状态查询：开关/亮度/温度/模式、三处状态一致、历史曲线、成功/失败/超时反馈 | 设备模拟器 + 命令链路 + WebSocket + `devices` 页 |
| F5 | 一键控制策略：回家/离家/睡眠/观影/晨起、条件+动作+延时、温控按季节/室内外温度/湿度动态计算、滞回、过程反馈 | `strategy/comfort.py`、`strategy/planner.py`、`strategy/scene_service.py` |

### 选做（E1 / E3）

- **E1 环境感知与自适应**：模拟温度、湿度、光照、人体存在；高湿自动除湿、光线不足且有人自动开灯、无人自动关灯；规则带优先级、冷却时间；用户手动操作后自动策略进入 **接管 TTL**（默认 30 分钟）让位。
- **E3 自然语言控制**：`把客厅空调调到26度` → `{room, type, capability, value}` 四元组，并附带 `hassIntent`（如 `HassSetTemperature` / `HassTurnOn`）；大模型可选（环境变量配置 OpenAI 兼容接口），不可用时自动降级为关键词解析；多设备/全关等危险操作需要 HMAC 确认令牌，设备类型可通过 `ASSIST_ALLOWED_TYPES` 白名单收紧；`/api/assist` 对话接口支持多轮上下文复用；设备短名别名（如“主灯”）与房间/设备消歧由 `/api/nl/execute` 统一处理；`/assist` 语音前端用浏览器 Web Speech 识别中文并可选播报回复；浏览器云端识别不可用（如 `network` 错误）时可改用后端 Vosk 离线模型识别。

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
- MQTT：`localhost:1883`（用户名/密码 `smarthome` / `smarthome`，主题前缀 `smarthome`）
- MQTT TLS：`localhost:8883`（CA 自动生成，证书位于 `mqtt-certs` volume）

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
| `guest` | `guest123` | 访客（只读） |

- 离线语音识别（可选）：浏览器 Web Speech 依赖外部网络；若需完全离线语音输入，安装 Vosk 模型后启动即可：

```powershell
cd backend
.\.venv\Scripts\pip install -r requirements.txt
.\tools\download_speech_model.ps1
```

> 未安装模型时语音页仍可用浏览器 Web Speech 或文字输入；模型目录可通过环境变量 `SPEECH_MODEL_DIR` 覆盖，`backend/models/` 已加入 `.gitignore`。
> 本地默认数据库为 `backend/smart_home.db`（SQLite）；容器通过 `DATABASE_URL` 使用 PostgreSQL。首次启动会自动建表并写入演示家庭：11 个区域、131 个图元、88 件家具、38 台设备、5 个场景和 4 条自动规则。

---

## 3. 目录结构

```
smart-home/
├── frontend/                 # Home3D fork + 智能家居应用层
│   ├── src/
│   │   ├── api/              # client / endpoints / WebSocket
│   │   ├── components/       # canvas、layout、devices
│   │   ├── engine/           # Home3D 约束/碰撞/依赖引擎（保留）
│   │   ├── hooks/            # 户型持久化适配器 / 语音识别封装
│   │   ├── pages/            # Login / Editor / Devices / Assist / Scenes / Settings 等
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
├── docker/                   # Mosquitto 等容器配置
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

场景由 `actions[]` 描述，`target` 支持 `{room, type}`、`{type}` 或 `{deviceId}`；`value: "auto"` 表示由温控模型计算。内置回家、离家、睡眠、观影、晨起 5 个场景；执行时逐条下发，通过 `scene.progress` 推送步骤、状态与解释；前端同时轮询 `/api/scenes/runs/{id}` 兜底，WS 断线也能看到最终结果。

### 4.6 3D 渲染与 2D 平面编辑

- 户型编辑页专注 2D 平面：移除「3D 视图」切换与 `Canvas3D` 编辑器视图，顶部只保留静态「2D 平面」标识；3D 展示统一由只读全景首页 `/view3d` 承载
- 2D 画布家具方块不再显示 `SOFA` / `AC` / `LGT` 等英文缩写，只显示放大的中文名称（13–22px 自适应、最多两行）；插座/传感器等微小方块用单字中文提示（插/感/灯等）
- 选中边框与控制点改为 Lens 薄荷绿；拖拽预览同样只显示放大中文名称
- `FurnitureModels3D.jsx` 维护“家具类型 → 3D 模型”注册表，供全景首页使用；空调、灯、窗帘、除湿机等设备叠加实时状态效果
- 全景首页演示户型为用户调整后的不规则 168㎡ 布局：设备平台、次卧1、餐厅、厨房、双卫、主卧、客厅、玄关、次卧2 和阳台；2D 首次加载自动适配全图
- PBR 材质由 `utils/proceduralTextures.js` 运行时生成木地板、木纹、织物、石材、石膏与地毯贴图；Lens 浅色主题下已提亮全景灯光与底座
- 全景页保持按需渲染、静态阴影与环境光贴图缓存；性能数据见 `docs/benchmark-view3d.md`

### 4.7 实体模型与 MQTT

系统在设备之上增加了 Home Assistant 风格的实体层：

```
Area（房间） → Device（设备实例） → Entity（实体）
```

- 一个空调设备会派生 `climate.ac_1`、`sensor.ac_1_current_temp`、`sensor.ac_1_humidity` 三个实体。
- 一个环境传感器会派生温度、湿度、光照、人体存在四个实体。
- 实体字段包括 `entity_id`、`unique_id`、`domain`、`state`、`attributes`、`unit`、`device_class`、`state_class`、`available`、`last_changed`、`last_reported`。
- 实体状态历史写入 `entity_state_logs`，用于详情页曲线与时间线。
- 设备页的实体标签可直接跳转到实体详情页，详情页支持按领域下发服务调用（如 `turn_on`、`set_temperature`、`set_cover_position`）。

MQTT 主题契约（默认前缀 `smarthome`）：

| 方向 | 主题 | 说明 |
|---|---|---|
| 服务端 → 客户端 | `smarthome/<entity_id>/state` | retained JSON 状态、属性、可用性 |
| 服务端 → 客户端 | `smarthome/<entity_id>/config` | retained 实体元数据 |
| 客户端 → 服务端 | `smarthome/<entity_id>/set` | `{"service":"turn_on","data":{}}` |
| 服务端 ↔ Broker | `smarthome/bridge/availability` | 桥 LWT，retained `online` / `offline` |
| 服务端 → 客户端 | `smarthome/bridge/heartbeat` | 桥心跳 JSON（连接、导入数、重连次数） |

示例：

```bash
mosquitto_pub -h localhost -u smarthome -P smarthome \
  -t "smarthome/light.light_1/set" -m '{"service":"turn_on","data":{}}'
mosquitto_sub -h localhost -u smarthome -P smarthome \
  -t "smarthome/light.light_1/state" -C 1
```

TLS 8883（证书由 `mqtt-certs` 一次性容器生成）：

```bash
docker cp smart-home-mqtt:/mosquitto/certs/ca.crt ./ca.crt
mosquitto_pub -h localhost -p 8883 --cafile ./ca.crt \
  -u smarthome -P smarthome -t "smarthome/light.light_1/set" -m '{"state":"ON"}'
```

后端在 Compose 中默认走 `8883 + CA`；本地开发可通过 `MQTT_TLS=false` 使用明文 1883。

演示密码由 Mosquitto 容器启动时生成，可在根目录 `.env` 中通过 `MQTT_USERNAME` / `MQTT_PASSWORD` 覆盖。

MQTT 未启用或 Broker 不可用时，模拟器、WebSocket 和页面控制仍可正常工作。

### 4.8 Home Assistant MQTT Discovery

开启 `MQTT_HA_DISCOVERY=true` 后，桥会为每个实体发布 HA Discovery 配置：

```text
homeassistant/<domain>/smart_home/<entity_id>/config
```

覆盖：

- `light`：JSON schema、亮度、色温
- `switch`：ON/OFF
- `sensor` / `binary_sensor`：value_template 读取 `value_json.state`
- `cover`：OPEN/CLOSE/set_position、当前位置
- `climate`：mode/temperature/fan_mode 分主题命令与状态
- `humidifier`：目标湿度、模式
- `media_player`：音量、信号源

真实 Home Assistant 只要连接同一个 Mosquitto，即可自动发现设备；无需手写 YAML。

反向导入同样可用：开启 `MQTT_DISCOVERY_IMPORT=true`（默认开启）后，后端订阅外部
`homeassistant/+/+/config` 与 `homeassistant/+/+/+/config`，自动把外部 HA 设备/实体
写入 `devices`（`type_key=external`）与 `entities`：

- 同一 `device.identifiers` 的多个 discovery 配置归入同一设备
- 实体 ID 形如 `sensor.ext_<设备标识>_<对象>`，并保留 `state_topic`、`value_template`
- 订阅到外部 state topic 后自动更新实体状态并写入 `entity_state_logs`
- 自身发布的 `smart_home` 节点会被忽略，避免自我导入
- 重复的 retained config 幂等处理，重连后自动恢复订阅
- `/api/integrations/mqtt/status` 返回 `importedEntities` / `importedMessages`

```bash
# 模拟一个外部设备，几秒后可在 /api/entities 中看到 sensor.ext_esp32_01_temp
mosquitto_pub -h localhost -u smarthome -P smarthome -r \
  -t "homeassistant/sensor/esp32/temp/config" \
  -m '{"name":"阳台温度","unique_id":"esp32_temp","state_topic":"esp32/temp/state",
       "value_template":"{{ value_json.temperature }}","unit_of_measurement":"°C",
       "device":{"identifiers":["esp32-01"],"name":"ESP32 传感器"}}'
mosquitto_pub -h localhost -u smarthome -P smarthome \
  -t "esp32/temp/state" -m '{"temperature":23.6}'
```

导入的实体只读展示；控制外部设备需要由外部 HA 或设备自身的命令主题完成。

#### 设备可用性与重连

- 桥连接时设置 LWT：异常断线由 Broker 将 `smarthome/bridge/availability` 置为 `offline`；正常启动/重连发布 `online`。
- HA Discovery 的 `availability` 同时包含实体主题与桥主题，`availability_mode=all`，桥掉线时 HA 中的实体统一显示不可用。
- 桥每 `MQTT_BRIDGE_HEARTBEAT_S`（默认 30s）发布 `smarthome/bridge/heartbeat`，包含连接状态、导入实体数和重连次数。
- 外部导入设备的 `availability_topic` 会被订阅，收到 `online`/`offline`（含设备 LWT）后同步 `device.online` 与 `entity.available`。
- 外部设备超过 `DEVICE_OFFLINE_TIMEOUT_S`（默认 120s）没有状态/可用性消息时自动标记离线，后台每 15s 扫描一次；重新收到消息即恢复在线。
- 离线超时只作用于导入的 `external` 设备，模拟器与 F1–F5 演示设备不受影响。
- WebSocket 推送 `device.availability` 事件，设备页在线状态实时刷新。
- `/api/integrations/mqtt/status` 返回 `lastConnectedAt`、`lastDisconnectedAt`、`lastHeartbeatAt`、`reconnects`、`deviceOfflineTimeout`。

#### 集成管理页

`/integrations` 汇总 MQTT 运维信息：

- 连接状态、Broker、TLS/认证、基础主题、Discovery 前缀、发布数、待处理触发器。
- 外部导入实体数、导入消息数、离线超时、桥可用性/心跳主题与最后心跳时间。
- 「手动重连」重建 MQTT 客户端并重新握手；「重新发布发现」重发全部实体 config/state/discovery。
- 主题订阅列表与逐实体状态/命令主题，页面每 8 秒自动刷新。

### 4.9 自动化引擎

`automations` 表保存 HA 风格的 Trigger / Condition / Action：

- 触发器：state、numeric_state（above/below/for）、time、mqtt、webhook、sun
- 条件：state、numeric_state、time、and/or/not
- 动作：service（支持多实体）、delay、choose、repeat、notification、scene、parallel、variables
- `notification` 动作通过 WebSocket 推送 toast，并持久化到通知中心历史
- 每次执行写入 `automation_runs.trace`，页面可查看逐动作结果
- 引擎每 2 秒评估一次，运行状态可通过 `/api/automation/status` 查看
- `sun` 触发器按 `SUN_LATITUDE` / `SUN_LONGITUDE` / `SUN_TIMEZONE_OFFSET` 计算日出日落，支持 `offset`（如 `-00:30:00`），每天只触发一次
- `webhook` 触发器由 `POST /api/webhook/{webhook_id}` 触发，请求体存入 run trigger；动作的 `data`、通知标题/正文支持 `{{ trigger.payload.* }}` 模板
- 模板支持 `{{ states('sensor.x') }}`、`{{ state_attr('sensor.x', 'unit') }}`、`{{ is_state('light.x', 'on') }}` 与 `| int` / `| float` / `| round` / `| lower` / `| upper` 过滤器
- `variables` 动作可为后续动作定义变量，模板精确占位会保留数字/布尔/列表/对象类型
- 条件支持 `{"condition":"template","value":"{{ is_state('light.light_1','on') }}"}`；不执行任意 Jinja 控制流或算术比较
- `notification` / `service` 动作中的模板支持嵌套路径与类型保留（如温度数值仍为数字）

#### 可视化编辑器

`/automations`（自动重定向到 `/linkage?tab=automations`）的新增与编辑均使用表单，不再要求手写整段 JSON：

- 触发器表单覆盖 `state`、`numeric_state`（above/below/for）、`time`、`sun`、`mqtt`、`webhook`
- 条件支持 state / numeric_state / time / template，可添加多条并逐条删除
- 动作支持 service（多实体 + JSON 数据）、delay、notification、scene，可调整顺序
- 实体字段提供当前实体列表的 datalist 补全；提交前校验必填项、数值格式与 JSON 结构
- 「高级 JSON 模式」用于 `choose` / `repeat` / `parallel` / `variables` 等可视化表单未覆盖的动作；编辑这类已有自动化时会自动进入高级模式，切换前会做结构校验

#### 运行历史与失败重试

- 自动化卡片上的「历史」按钮加载 `/api/automation/{id}/runs`，展示状态、开始时间、耗时与尝试次数；点击任一条可查看逐动作 trace
- 动作序列返回失败时，引擎按整段动作重试；默认最多 2 次、线性退避 `AUTOMATION_RETRY_DELAY_S × (attempt + 1)`，可在 `.env` 中关闭或调整
- 每次重试都会写入 `automation_runs.trace`（`action: "retry"`），记录第几次失败、等待时间与最终成功/失败
- `/api/automation/status` 的 `retry` 字段返回当前策略：`enabled`、`maxRetries`、`delaySeconds`

示例：

```json
{
  "trigger": {"platform": "numeric_state", "entity_id": "sensor.ac_1_current_temp", "above": 30, "for": 30},
  "conditions": [{"condition": "state", "entity_id": "binary_sensor.sensor_1_occupancy", "state": "on"}],
  "actions": [
    {"service": "turn_on", "target": {"entity_id": "climate.ac_1"}},
    {"service": "set_temperature", "target": {"entity_id": "climate.ac_1"}, "data": {"temperature": 26}}
  ]
}
```

Webhook + 模板：

```json
{
  "trigger": {"platform": "webhook", "webhook_id": "doorbell"},
  "actions": [
    {"notification": "{{ trigger.payload.place }} 有人按门铃", "title": "门铃"},
    {"service": "set_temperature", "target": {"entity_id": "climate.ac_1"},
     "data": {"temperature": "{{ trigger.payload.temp }}"}}
  ]
}
```

```bash
curl -X POST http://localhost:8000/api/webhook/doorbell \
  -H "Content-Type: application/json" -d '{"place":"前门","temp":26}'
```

变量与实体状态模板：

```json
{
  "trigger": {"platform": "webhook", "webhook_id": "doorbell"},
  "conditions": [
    {"condition": "template", "value": "{{ is_state('binary_sensor.sensor_1_occupancy', 'on') }}"}
  ],
  "actions": [
    {"variables": {
      "who": "{{ trigger.payload.place }}",
      "room_temp": "{{ states('sensor.sensor_1_temperature') | float | round }}"
    }},
    {"notification": "{{ who }} 有人按门铃，客厅 {{ room_temp }}℃", "title": "门铃"},
    {"service": "turn_on", "target": {"entity_id": "light.light_1"}}
  ]
}
```

日出/日落（默认北京坐标，可通过环境变量覆盖）：

```json
{"platform": "sun", "event": "sunrise", "offset": "-00:30:00"}
```

`GET /api/automation/status` 的 `sun` 字段返回当天日出/日落时间。

### 4.10 通知中心

- `notification` 动作在推送 WebSocket toast 的同时写入 `notifications` 表，包含标题、正文、来源与创建时间
- 通知中心入口位于顶部「更多」菜单；`/notifications` 页面展示持久化历史，支持全部/未读筛选、单条标记已读与全部已读；「更多」按钮显示未读角标
- 通知按家庭隔离，接口返回 `items` 与 `unread`；已读状态记录在 `readAt`
- 页面刷新或重新登录后历史仍在，WebSocket 新通知会即时增加未读角标

### 4.11 审计日志

- `audit_logs` 表记录登录、设备命令、场景执行、户型修改等关键操作（操作者、动作、目标、详情、时间）
- `/audit` 页面支持按时间范围、操作者、动作、目标筛选，详情 JSON 可展开查看
- `GET /api/audit` 返回 `items/total/limit/offset`；`GET /api/audit/actions` 提供动作下拉选项
- 查询接口仅管理员可访问；单页最多返回 200 条，默认查询最近 24 小时

### 4.13 用户与角色

- 角色矩阵集中在 `backend/app/core/permissions.py`：`admin` 拥有 `view/control/edit/admin`，`member` 拥有 `view/control/edit`，`guest` 仅 `view`
- `POST /api/auth/login` 与 `GET /api/auth/me` 返回 `role` 和 `permissions` 数组，前端按权限决定控件状态
- 设备/实体命令、场景执行、自动化手动运行需要 `control`；户型、家具、场景/自动化编辑、Dashboard 布局、环境模拟与设置修改需要 `edit`
- 审计查询、MQTT 重新发布/重连仅 `admin` 可调用；越权请求返回 `403`
- 访客登录后概览页显示只读提示，设备开关与场景按钮禁用、布局入口隐藏，运维菜单不含审计；成员可正常控制与编辑，但看不到审计入口

### 4.14 长期 API Token

- `POST /api/auth/tokens` 为当前用户签发长期 Bearer Token，明文仅在创建响应中返回一次；数据库 `api_tokens` 仅保存 SHA-256 哈希与前缀
- `GET /api/auth/tokens` 列出当前用户的 Token（名称、前缀、状态、创建/最近使用/过期/撤销时间），不会返回明文或哈希
- `DELETE /api/auth/tokens/{id}` 仅允许撤销自己的 Token；撤销、过期或无效 Token 统一返回 `401`
- Token 自动继承创建者的角色与权限：管理员 Token 可写，成员 Token 可控制与编辑，访客 Token 仅可读
- 支持可选 `expiresInDays`（0 或省略表示永不过期，最大 3650 天），每次使用会刷新 `lastUsedAt`

```bash
# 创建（将 $JWT 换成登录返回的 access_token）
curl -X POST http://localhost:8000/api/auth/tokens \
  -H "Authorization: Bearer $JWT" -H "Content-Type: application/json" \
  -d '{"name":"Home Assistant","expiresInDays":30}'

# 使用长期 Token 调用 API
curl http://localhost:8000/api/entities -H "Authorization: Bearer shp_xxx"
```

### 4.15 登录限流、失败锁定与审计

- 默认同一用户名在 300 秒内失败 5 次即锁定 300 秒，锁定期间返回 `429` 并带 `Retry-After` 头；换 IP 不能绕过账号锁定
- 同一客户端 IP 默认每 60 秒最多 100 次失败尝试，超过后返回 `429`，防止批量撞库
- 成功登录会清除该账号的失败计数；失败、触发锁定、锁定期间被拦截分别写入审计动作 `auth.login.failed`、`auth.login.locked`、`auth.login.blocked`
- 审计详情记录原因、剩余重试秒数与客户端 IP，不记录密码；管理员可在 `/audit` 按动作筛选
- 可通过 `LOGIN_MAX_ATTEMPTS`、`LOGIN_WINDOW_SECONDS`、`LOGIN_LOCKOUT_SECONDS`、`LOGIN_IP_MAX_ATTEMPTS`、`LOGIN_IP_WINDOW_SECONDS` 调整
- 限流状态保存在进程内存中，多 worker 各自计数；审计表是持久记录。登录锁定按用户名生效，不依赖反向代理传递的客户端 IP

### 4.16 配置备份与恢复

- `GET /api/backup/export` 导出当前家庭的房间、户型、家具、设备、场景、自动化、设置与 Dashboard 布局；备份文件带 `version/exportedAt/home/summary/tables`
- 备份不包含用户、密码哈希、API Token、审计日志、通知、命令与状态历史，可安全用于演示与迁移
- `POST /api/backup/restore` 用上传的 JSON 覆盖当前配置；恢复时重新分配主键、重映射房间/家具引用，并根据设备状态重建实体
- `GET/POST /api/backup/snapshots` 列出/创建手动快照，`POST .../{id}/restore` 恢复快照，`DELETE .../{id}` 删除快照
- 后端定时任务默认每 24 小时生成一份 `scheduled` 自动快照，只保留最近 10 份；可用 `BACKUP_SNAPSHOT_ENABLED`、`BACKUP_SNAPSHOT_INTERVAL_S`、`BACKUP_SNAPSHOT_RETENTION` 调整
- 设置页「配置备份与恢复」面板仅管理员可见，支持立即快照、导出 JSON、上传恢复、快照恢复与删除

### 4.17 健康检查与运行时指标

- `GET /api/health` 公开只读，返回 `status`（`ok` / `degraded`）、`reasons`、`uptimeSeconds`、`timestamp` 与服务版本
- `checks` 汇总数据库连通性与延迟、WebSocket 客户端数、MQTT 启用/连接状态、自动化引擎状态与最近错误
- `metrics` 暴露 `wsClients`、`databaseLatencyMs`、`mqttPublished`、`mqttReconnects`、`mqttImportedEntities`、`automationRunning`、`automationPending`、`automationLastTick`
- `queues` 暴露自动化待触发队列、MQTT 待处理触发器与 WebSocket 连接数，便于容器探针和排障
- 数据库检查失败、已启用但未连接的 MQTT、或自动化引擎最近一次 tick 失败时返回 `degraded` 并列出原因；HTTP 仍为 `200`，探针可读取 JSON 决定告警策略

### 4.18 Assist 意图注册表

- `backend/app/strategy/intents.py` 维护稳定的 HA 风格意图：`HassTurnOn`、`HassTurnOff`、`HassToggle`、`HassSetTemperature`、`HassSetBrightness`、`HassSetColorTemperature`、`HassSetHumidity`、`HassSetFanSpeed`、`HassSetVolume`、`HassSetPosition`、`HassGetState`
- `GET /api/nl/intents` 返回意图名称、说明、服务、支持领域、`valueKey` 与 `dangerous` 标记，供前端/外部客户端发现能力
- `parse_intent()` 与 LLM 解析结果都会附带 `hassIntent`：包含 `name/service/domain/serviceData/slots`；例如“把客厅空调调到26度”返回 `HassSetTemperature` 与 `{"temperature": 26}`
- 所有设备/全部关闭等需要确认的指令会把 `hassIntent.dangerous` 置为 `true`，为后续 H6.5 危险操作确认提供统一入口

### 4.19 Assist 对话 API 与多轮上下文

- `POST /api/assist/conversations` 创建对话，`GET /api/assist/conversations` 列出当前用户对话，`GET /api/assist/conversations/{id}` 返回消息历史
- `POST /api/assist/conversations/{id}/messages` 追加一条用户消息，返回助手回复、解析结果、`hassIntent` 与更新后的上下文；消息持久化在 `conversations` / `conversation_messages`
- 多轮上下文记住最近一次明确的房间与设备类型：先“把客厅空调调到26度”，再说“调到24度”会自动复用 `客厅 / ac`，并返回 `usedContext`、`followUp`
- “所有/全部”指令不会继承房间上下文，仍按全局目标解析并返回 `needsConfirmation`，避免把“关闭所有灯”误缩窄到上一个房间
- 对话按家庭与用户隔离，其他用户访问返回 `404`；空白消息返回 `422`

### 4.20 实体别名与房间/设备消歧

- `GET /api/assist/aliases` 返回每台设备的派生别名：完整设备名（如 `客厅主灯`）与去掉房间前缀的短名（如 `主灯`），同时带房间、类型与实体 ID
- `POST /api/nl/execute` 会优先匹配文本中的设备别名；最长别名优先，所以“打开客厅主灯”不会误匹配其他房间的“主灯”
- 没有明确设备且匹配到多个目标时返回 `requiresDisambiguation: true`、`candidates` 与 `rooms`，不再静默控制全部设备；“所有/全部”指令仍按多设备确认流程处理
- 只给房间不给设备（如“打开客厅”）同样返回候选设备列表；可补充房间或完整设备名后重试
- Assist 对话接口的 `resolution` 字段同步返回候选与 `source`（`alias` / `filter`），回复中会提示用户选择具体设备

### 4.21 语音前端（浏览器 Web Speech + 后端离线 Vosk 回退）

- `/assist` 语音助手页：左侧对话列表、右侧聊天气泡，复用 `GET/POST /api/assist/conversations` 与消息接口保存多轮上下文
- 话筒按钮使用 `window.SpeechRecognition || window.webkitSpeechRecognition`，语言固定 `zh-CN`；`interimResults` 实时显示“识别中”，最终结果去除尾部标点后自动发送
- 不支持 Web Speech 的浏览器自动降级为文字输入并禁用话筒；`not-allowed`、`no-speech`、`audio-capture` 等错误码转换为中文提示
- 助手回复可用 `speechSynthesis` 播报，默认开启、可一键关闭；气泡展示 `hassIntent` 服务名与“沿用了上一轮上下文”标记
- 离线回退：`GET /api/speech/status` 上报 Vosk 模型是否可用；可用时语音页改为本地录音（MediaRecorder → decodeAudioData → 16kHz 单声道 WAV，见 `frontend/src/utils/pcm.js`），`POST /api/speech/transcribe` 返回识别文本。模型默认 `backend/models/vosk-model-small-cn-0.22`，用 `tools/download_speech_model.ps1` 下载；Windows 中文目录下 Vosk 无法加载时自动改用 ASCII 临时目录 junction/复制
- 默认不依赖外部语音服务：浏览器识别不可用时自动降级为文字输入或后端 Vosk 离线识别；语音页只负责识别与对话展示，真正的设备执行统一走 `/api/nl/execute` 的白名单与确认令牌
- 页面与导航独立于 F1–F5 演示路径，不改变原有户型编辑、设备、场景与自然语言执行流程

### 4.22 危险操作确认与白名单

- 安全策略集中在 `backend/app/strategy/safety.py`：`ASSIST_ALLOWED_TYPES` 非空时只允许列出的设备类型，空列表表示不限制；`ASSIST_CONFIRM_TYPES`（默认 `socket`）中的类型即使只命中一台设备也视为高危
- 全局/多设备指令（如“关闭所有灯”）与高危类型动作返回 `requiresConfirmation`、`dangerousReasons`、`targets`，以及绑定本次请求的 `confirmationToken` 和 `confirmationExpiresAt`
- 令牌使用 HMAC 签名，绑定操作者、规范化文本与解析出的设备 ID，默认 120 秒过期（`ASSIST_CONFIRM_TTL_S`）；只发 `confirm: true` 不再放行，缺失、篡改、过期、换文本或换设备均返回 `422`
- 白名单命中时返回 `blockedByWhitelist`、`blocked` 设备清单与中文提示，并写入 `assist.blocked` 审计；成功确认写入 `assist.confirmed` 审计，设备命令本身仍保留原有审计
- 设备中心自然语言条展示危险原因、目标设备与“确认执行”按钮；修改输入会清除旧令牌，白名单拦截时展示被拦截设备且不显示执行结果

### 4.23 HA 兼容状态契约

- `GET /api/states` 把现有 `entities` 投影为 Home Assistant `State`：`entity_id`、`state`、`attributes`、`last_changed`、`last_reported`、`context`；支持重复 `entity_id` 查询参数筛选
- `GET /api/states` 需要登录，未携带 JWT/长期 Token 返回 `401`；响应不改变 `/api/entities` 现有字段
- WebSocket `/ws/state?token=` 保留原有 `snapshot`、`device.state`、`env.latest` 推送，同时接受 HA 风格 JSON 请求：
  - `{"id":1,"type":"get_states"}` → `{"id":1,"type":"result","success":true,"result":[...状态...]}`
  - `{"id":2,"type":"subscribe_events","event_type":"state_changed"}` → 订阅实体状态变化；事件格式为 `{"id":2,"type":"event","event":{"event_type":"state_changed","data":{"entity_id","old_state","new_state"},"time_fired"}}`
  - `{"id":3,"type":"unsubscribe_events","event_type":"state_changed"}` → 取消订阅
- 状态变化事件由设备命令、模拟器、户型同步及外部 MQTT Discovery 状态写入统一触发；`old_state` 为变更前快照，首次创建实体时为 `null`
- 订阅按连接隔离：只有订阅了 `state_changed` 的 WebSocket 会收到 HA 事件，原有前端仍接收全量设备/环境推送

### 4.24 HA 服务注册表与服务调用

- `GET /api/services` 返回 `domain`、中文 `name` 与 `services`；每个服务包含 `name`、`description`、`fields` 与 `target`，字段使用 HA 风格 `selector`（`number` / `select`），客户端可直接据此生成表单
- 覆盖 light、switch、climate、cover、humidifier、media_player 六个领域，服务集合与 `resolve_service_command` 保持一致（如 `light.set_brightness`、`climate.set_temperature`、`cover.set_cover_position`、`media_player.volume_set`）
- `POST /api/services/{domain}/{service}` 请求体：`{"target": {"entity_id" | "device_id" | "area_id": ...}, "data": {...}, "requestId": "..."}`，需要 `control` 权限
- 目标解析：显式 `entity_id` 必须与领域匹配，否则 `422`；`device_id` / `area_id` 自动按领域过滤，结果去重；不存在的实体/设备返回 `404`，缺少目标返回 `422`
- 执行复用 `EntityService.command`，保留命令审计、重试、MQTT 发布与 `state_changed` 事件；服务数据在同一请求的所有设备执行前统一校验，缺失必填参数直接 `422`
- 响应：`{"domain","service","success","count","changed":[...HA State...],"results":[{"entityId","status","error","commandId","requestId","capability","value"}]}`；单实体失败会出现在 `results` 中并令 `success=false`，不中断其他实体
- 未登录 `401`，访客 `403`；不改变 `/api/entities`、F1–F5 页面与既有演示路径

### 4.25 HA 注册表视图

- `GET /api/config/areas`：返回 `id`/`area_id`（`room_<id>`）、`name`、`icon`、`floor_id`、`aliases`、`labels`、`picture`
- `GET /api/config/devices`：返回 `id`、`name`、`area_id`、`platform`、`type_key`、`manufacturer`、`model`、`model_id`、`identifiers`、`connections`、`disabled_by`、`hidden_by`、`entry_type` 等；内置演示设备 `platform=demo`，MQTT 导入设备 `platform=mqtt`
- `GET /api/config/entities`：返回 `id`/`entity_id`、`unique_id`、`name`、`domain`、`platform`、`device_id`、`area_id`、`entity_category`、`disabled_by`、`hidden_by`、单位与 device/state class
- 传感器领域附属在可执行设备上的读数（如空调室温/湿度、除湿机湿度）标记 `entity_category=diagnostic`；环境传感器设备自身的读数保持 `null`
- 查询筛选：`/devices` 支持 `area_id`、`platform`；`/entities` 支持 `domain`、`area_id`、`device_id`、`platform`；`area_id` 同时接受 `room_3` 与 `3`，非法值返回 `422`
- 三个接口均只读，需要登录，访客可查看；不新增数据表，也不改变 `/api/entities` 与现有页面

### 4.26 HA 共享卡片与设计变量

- 新增 `src/constants/haTokens.js`：`STATE_TONES`（active/inactive/unavailable/unknown）、`isEntityActive`、`entityTone` 与 `DENSITIES`（标准/紧凑）
- 新增 `src/components/ha/`：
  - `EntityCard`：`variant="grid"` 用于实体列表，`variant="tile"` 用于 Dashboard；保留 `.entity-card` / `.dash-entity` 旧类名与 `entity-toggle-*` 测试 id
  - `EntityRow`：单行实体视图，展示状态色点、领域与 entity_id
  - `AreaCard`：区域外壳，`variant="panel"`（Dashboard）与 `variant="section"`（实体页）共享标题与计数
- `smart.css` 增加 `--ha-state-*` 状态色与 `--ha-density-*` 间距 tokens；活动/不可用状态在卡片边框、状态徽标与圆点上保持一致
- Dashboard 区域卡片改用 `AreaCard` + `EntityCard`；实体页改用共享卡片，并新增「卡片/列表」视图切换与「标准/紧凑」密度选择
- 保留原有 F1–F5 页面结构、类名与门禁选择器；新增 `tests/ha-entity-cards.spec.ts` 用真实 `/api/entities` 响应结构验证卡片、状态色、密度与列表视图

### 4.27 MoreInfo 弹窗

- `src/components/ha/MoreInfoDialog.jsx`：通过 `createPortal` 渲染遮罩层，点击实体卡片/磁贴即打开，不改变当前路由
- 打开时并行读取 `GET /api/entities/{id}` 与 `/history`；先展示列表中的状态，再补齐属性与历史，加载失败显示中文错误
- 顶部显示实体名、entity_id、当前状态与领域；属性区使用 `ATTRIBUTE_LABELS` 中文化，长列表可滚动
- 数值历史使用共享 `Sparkline` 绘制曲线；状态型实体显示说明，不伪造曲线
- 快捷动作复用 `EntityControls`（灯亮度/色温、温控温度/模式、窗帘开合、除湿机湿度、媒体音量/输入源、开关），调用成功即时刷新弹窗与背后的卡片状态，失败显示错误
- 关闭方式：右上角按钮、底部「关闭」、点击遮罩、`Esc`；打开时锁定页面滚动。页脚保留「打开完整详情」链接按需跳转
- Dashboard 与实体列表统一接入；新增 `tests/ha-more-info.spec.ts` 模拟真实 API 验证不跳页、快捷动作、遮罩/ESC、传感器曲线与 Dashboard 磁贴

### 4.28 区域与设备详情页

- `src/api/endpoints.js` 新增 `registryApi`（`/api/config/areas|devices|entities`）与 `stateApi`（`/api/states`）；注册表元数据与状态在页面侧按 entity_id 合并
- `/entities` 区域实体合并页：读取注册表设备、实体与状态，按区域展示区域卡片、设备标签、实体卡片与运行中统计；设备标签跳转设备详情，实体卡片打开 MoreInfo；旧 `/areas` 路由自动重定向到 `/entities`，导航保留单个「实体」入口
- `/devices/:deviceId` 设备详情页：展示平台、型号、制造商、对象 ID、identifiers、区域与关联实体；实体卡片打开 MoreInfo；未知设备显示空态并可返回设备中心
- `src/components/ha/EntityMoreInfo.jsx`：抽出 MoreInfo 的状态、快捷动作、属性与历史曲线组件；弹窗和实体详情页共用，实体详情页替换原有重复控制/属性实现
- `src/utils/registry.js`：注册表实体 + HA 状态 → 共享卡片结构，并提供状态索引与区域分组；新增单元测试覆盖缺省状态与未分配区域
- 新增 `tests/ha-registry-pages.spec.ts` 模拟真实注册表/状态响应，验证区域聚合、设备详情、MoreInfo 入口与实体详情复用；不修改 F1–F5 演示路径

### 4.29 Service Call 对话框

- `src/api/endpoints.js` 新增 `serviceApi`：读取 `/api/services` 注册表并调用 `POST /api/services/{domain}/{service}`
- `src/components/ha/ServiceCallDialog.jsx`：领域/服务下拉、目标类型（实体/设备/区域）与目标输入；实体入口自动预填当前 entity_id，设备/区域自动预填设备与区域 ID
- 参数按服务 `fields` 的 `selector` 生成：`number` → 数字输入（min/max/step）、`select` → 下拉、`boolean` → 勾选，其余为文本；必填字段使用原生 `required`
- 提交状态：`pending` 显示「执行中…」并禁用按钮；`success` 显示更新实体数、逐实体结果（成功/失败原因）；`error` 保留弹窗并显示后端中文错误
- 接入：实体卡片右下角扳手按钮（实体页/设备详情页）、实体详情页「调用服务」按钮；成功后刷新列表/详情
- `tests/ha-service-call.spec.ts` 模拟真实服务注册表与调用响应，验证字段生成、请求体、成功/失败状态、设备目标与详情页入口

### 4.30 仪表盘卡片编辑与命令面板

- `src/utils/dashboardLayout.js` 布局结构新增 `cards: { hidden, order }`：`normalizeLayout` 清洗未知/重复 ID，`applyCardLayout` 按保存顺序渲染并过滤隐藏卡片，`toggleCard`/`moveCard` 维护显隐和顺序
- Dashboard 布局面板新增「实体卡片」列表：勾选显示/隐藏、上下箭头排序；保存继续走 `PUT /api/dashboard/layout`，无需后端变更，刷新后保持
- 新增 `src/components/layout/CommandPalette.jsx`：`Ctrl/Cmd+K` 打开，搜索中文导航页面与 `/api/entities`；`↑/↓` 切换、`Enter` 跳转、`Esc`/遮罩关闭，页面按角色过滤审计入口
- `src/constants/navigation.js` 统一导航定义，AppNav 与命令面板复用；不改变 F1–F5 页面路径
- 新增 `tests/ha-dashboard-cards.spec.ts`、`tests/ha-command-palette.spec.ts` 与布局单元测试，验证隐藏/排序持久化、下次加载应用配置、页面/实体搜索跳转与键盘操作

### 4.31 2.5D 全景展示

- 新增 `/view3d`「3D 全景」页面，使用透视相机（PerspectiveCamera）从户型中心正上方垂直俯视，仅保留一个固定视角，不支持旋转/缩放/拖拽
- 相机按户型包围盒与视口宽高自动计算取景高度，保证整个家始终完整可见
- 墙体改为实心材质，俯视展示不会遮挡家具与设备；客厅/餐厅使用石木地板，卧室使用木地板，厨卫与阳台使用石材地面
- 地板按墙体闭合空间计算：对正交墙体网格做连通填充，得到每个闭合空间的占地单元，并按空间内主要房间生成地板注解（石木/木/石材），渲染器按注解合并生成地板
- 页面为只读布局：不调用 `PUT /api/floorplan`，不提供家具拖动、墙体编辑或选择框；只保留设备状态查看与控制
- 点击场景中的设备模型或右侧设备列表，从点击位置展开快捷菜单；支持电源快捷开关和按能力元数据生成的控制项，Esc/点击空白关闭
- 灯具模型不再绘制，避免遮挡和视觉杂乱；房间开灯时由暖色点光源与地面光晕提亮，关灯时保持低照度，直接用明暗表达开关状态
- 按墙体网格把户型切分为房间区块：鼠标悬停时显示房间名称和地板注解；点击房间后右侧列表只显示该房间的设备、状态与控制项，可一键返回全部设备
- 性能：房间地板按材质合并为 4 个 Mesh、房间命中区域按房间合并为 14 个几何体、墙体合并为 2 个 Mesh，全景关闭后处理；Benchmark 结果见 `docs/benchmark-view3d.md`
- 设备状态由现有 WebSocket `device.state` 驱动；场景使用 `frameloop="demand"` 和静态阴影，只在户型/设备变化时重绘
- 新增 `tests/view3d.spec.ts`：验证正上方俯视、房间悬停筛选、快捷菜单与电源命令、且不会触发户型保存

### 4.32 灰白黑现代主题与性能

- 全站设计变量切换为灰白黑：背景 `#0a0a0a`、面板 `#141414`、文字 `#f5f5f5`、强调色 `#f5f5f5`，主按钮改为浅色底深色字
- 3D 场景改为中性白光、灰色地板/墙面与低饱和家具材质；家具选色统一降饱和，保留明暗层次
- 家具建模补充圆角、锥形桌腿、沙发座垫缝线/靠背垫、床品折线/床头板条、柜体踢脚/顶板/拉手等细节
- 设备控制改为从点击处展开的快捷菜单，带缩放/淡入动画，适配视口边界
- 路由改为 `React.lazy` + `Suspense`：首屏 JS 从约 1.8MB 降至约 265KB，Three/后处理只在进入 3D 页面时加载
- 页面、卡片、快捷菜单增加过渡动画，并支持 `prefers-reduced-motion`

### 4.12 概览 Dashboard（紧凑能源仪表盘）

- `/dashboard` 顶部为紧凑的 6 项指标条（实体总数、运行中、温度、湿度、存在、启用自动化），下方并排 5 张实时计量图表卡片：
  - **水表**：累计读数（m³）、今日用水、分时柱状图与用水高峰
  - **电表**：今日用电（kWh）、实时功率（W）、预计电费、分时面积图
  - **WiFi**：信号质量环形仪表、信号 dBm 折线、在线设备与延迟
  - **温度**：室内当前温度、室外温度虚线、室温/室外双曲线与最低/最高值
  - **湿度**：当前湿度、40–60% 舒适区间带、湿度曲线与最低/最高值
- 今日能源分布卡片：中心“家庭”节点 + 电表/水表/空调/照明/插座圆形节点与曲线连接，底部汇总今日用水、今日用电、预计电费、在线设备
- 紧凑实时表格：房间环境表（温度/湿度进度条、光照、有人/无人）与设备功率排行表（设备、房间、功率、负载条）
- 计量数据说明：水/电/WiFi 为按日期、环境与设备状态确定性推导的演示仪表；温度/湿度优先使用真实环境历史，历史过平或不足时用围绕当前读数的平滑曲线补齐；设备功率来自真实设备状态
- 快捷场景按钮直接触发场景；自动化摘要展示启用状态与最近触发时间。
- 布局持久化：`dashboard_layouts` 表保存区块顺序与显隐，`GET/PUT /api/dashboard/layout` 读写；页面「布局」面板可勾选显示区块
- 布局面板支持拖拽手柄调整区块顺序，拖拽时高亮落点；也可用上下箭头键盘排序，点击「保存布局」写入并立即重排概览页面
- 移动端布局：≤760px 指标卡两列、五张计量卡两列；≤430px 计量卡单列；页面无横向溢出
- `src/components/dashboard/OverviewCharts.jsx` 提供纯 SVG 折线/面积/柱状/环形仪表/能源流向图，无第三方图表库依赖；`src/utils/overviewMetrics.js` 负责五项计量与历史序列计算

### 4.33 简化导航与智能联动入口

- 顶部主导航只保留客户日常使用的 7 个入口：全景首页、概览、户型编辑、设备中心、语音、实体、智能联动
- 场景与自动化合并到 `/linkage`「智能联动」页，页内用「一键场景 / 自动化」两个页签切换；旧 `/scenes`、`/automations` 路由自动重定向到对应页签
- 日志、通知、审计、环境、集成、设置收进右上角「更多」菜单，管理员才可见审计入口；未读通知角标显示在「更多」按钮上
- 运维页面仍保留原路由与全部能力，只是不再占用主导航；移动端「更多」按钮保持可用

### 4.34 登录后全景首页与 Lens 光感设计系统

- 视觉令牌学习并参考开源项目 [design-systems](https://github.com/ruiqichenbiec/design-systems) 的 Lens 体系（MIT，© 2026 DayDreamInAReverie）：玻璃承载信息、光表达状态、弹性反馈；仅借鉴设计令牌与交互原则，未复制其 WebGL 渲染器代码
- 配色按 Lens「基础版 base」展示页的 60 / 30 / 10 比例组织：60% 雾蓝背景 `#cfdeed`，30% 白色玻璃/次级表面 `#e3edf7` / `rgba(255,255,255,0.68)`，10% 薄荷海沫绿强调色 `#2f9e6a` / `#52bb83`；正文深海军蓝 `#1d2433`，次级文字 `#4a5672`
- 面板圆角、细线与内高光阴影、药丸导航、玻璃卡片、按钮弹性按压与焦点环统一为 Lens 风格令牌，深色模式样式已替换为浅色光感主题
- **Lens 组件抄写**（`components/lens/LensComponents.jsx` + `lens-components.css`）：直接按 Lens 组件板复刻按钮、圆形图标按钮、拨动开关、选择胶囊/页签、进度条、状态选择块与凹陷选项等组件，替换项目原有对应控件；不再实现 WebGL 背景、指针折射透镜、点击涟漪或卡片倾斜等额外动态层
- 登录成功后默认进入 `/view3d` 全景首页，根路径与未匹配路由也回落到该页面；顶部品牌点击同样回到首页
- 页面上方显示四个实时信息卡片：当前日期（含星期）、当前时间（每秒刷新并显示问候语）、天气状态（由室外温度/湿度/光照推导，附室外温度）、湿度（客厅环境湿度，附室温）
- 3D 全景作为主体区域：画布按户型包围盒宽高比自适应，左右不再留大片空白；右侧设备列表利用剩余宽度多列展示；悬停房间显示名称与地板类型，点击房间筛选设备，点击设备打开快捷控制菜单；环境数据变化时信息卡片同步更新
- 登录页仍支持从原目标页跳转：被鉴权拦截的页面登录后会回到原地址

更长期的 HA 级任务拆分见 `docs/ROADMAP.md`。

第 12 周迭代一汇报（数据层、设备层、家具库与平面图基础）：`docs/week12/智能家居系统第12周迭代一汇报.docx`。

第 13 周检查二汇报（设备控制、状态同步与控制面板，可运行版本1）：`docs/week13/智能家居系统第13周检查二汇报.docx`。

无人值守推进脚本与 CLI 实测命令见 `docs/CLI-AUTOMATION.md`。

---

## 5. 主要接口

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/auth/login` | 登录，返回 JWT、角色与权限（失败限流后 429 + Retry-After） |
| GET | `/api/auth/me` | 当前用户、角色与权限 |
| GET/POST | `/api/auth/tokens` | 列出/创建长期 API Token（明文仅返回一次） |
| DELETE | `/api/auth/tokens/{id}` | 撤销当前用户自己的 API Token |
| GET/PUT | `/api/floorplan` | 读取/保存户型（保存需 `edit`） |
| GET | `/api/rooms` | 房间列表 |
| GET/POST | `/api/furniture-types` | 家具/设备类型库、注册新类型（需 `edit`） |
| GET/POST | `/api/furniture` | 家具列表、新增图元（需 `edit`） |
| PUT/DELETE | `/api/furniture/{objectId}` | 修改/删除图元（需 `edit`） |
| GET | `/api/devices` | 设备列表 + 能力 + 状态 + 实体摘要 |
| POST | `/api/devices/{id}/commands` | 下发设备能力命令（需 `control`） |
| GET | `/api/entities` | 实体列表（按领域/区域/设备/关键字筛选） |
| GET | `/api/entities/{entity_id}` | 实体详情、属性、MQTT 主题 |
| POST | `/api/entities/{entity_id}/commands` | HA 风格服务调用（需 `control`） |
| GET | `/api/entities/{entity_id}/history` | 实体状态历史 |
| GET | `/api/entities/{entity_id}/statistics` | 数值实体统计（min/max/mean/分桶） |
| GET | `/api/states` | HA 兼容状态列表（`entity_id/state/attributes/last_changed/last_reported/context`） |
| GET | `/api/services` | HA 服务注册表（domain/service/fields/selector/target） |
| POST | `/api/services/{domain}/{service}` | 服务调用，支持 entity/device/area 目标（需 `control`） |
| GET | `/api/config/areas` | HA 区域注册表（`area_id/name/floor_id`） |
| GET | `/api/config/devices` | HA 设备注册表（区域/平台/型号/identifiers，可筛选） |
| GET | `/api/config/entities` | HA 实体注册表（`unique_id/platform/entity_category`，可筛选） |
| GET | `/api/logbook` | 实体/场景/自动化统一时间线 |
| GET | `/api/integrations/mqtt/status` | MQTT 连接状态、发布/导入/可用性统计 |
| GET | `/api/integrations/mqtt/topics` | 基础主题、订阅模式与逐实体主题 |
| POST | `/api/integrations/mqtt/republish` | 重新发布全部发现/状态（需 `admin`） |
| POST | `/api/integrations/mqtt/reconnect` | 手动重建 MQTT 连接（需 `admin`） |
| GET/POST | `/api/automation` | 自动化列表、新建（新建需 `edit`） |
| PUT/DELETE | `/api/automation/{id}` | 修改、删除自动化（需 `edit`） |
| POST | `/api/automation/{id}/run` | 手动触发（需 `control`） |
| POST | `/api/webhook/{webhook_id}` | 外部 webhook 触发匹配自动化（无鉴权，使用不可猜测 ID） |
| GET | `/api/automation/{id}/runs` | 运行历史 |
| GET | `/api/automation/runs/{run_id}` | 单次 trace |
| GET | `/api/automation/status` | 引擎 lastTick/pending/running 与重试策略 |
| GET | `/api/notifications` | 持久化通知历史 + 未读数（`limit`、`unread_only`） |
| POST | `/api/notifications/{id}/read` | 单条标记已读 |
| POST | `/api/notifications/read-all` | 全部标记已读 |
| GET | `/api/health` | 健康检查、依赖状态与运行时/队列指标（公开只读） |
| GET | `/api/audit` | 审计日志查询（仅 `admin`） |
| GET | `/api/audit/actions` | 审计动作下拉选项（仅 `admin`） |
| GET/PUT | `/api/dashboard/layout` | 读取/保存概览区块顺序与显隐（保存需 `edit`） |
| GET | `/api/backup/export` | 导出当前配置 JSON（仅 `admin`） |
| POST | `/api/backup/restore` | 从 JSON 覆盖恢复配置（仅 `admin`） |
| GET/POST | `/api/backup/snapshots` | 列出/创建配置快照（仅 `admin`） |
| POST/DELETE | `/api/backup/snapshots/{id}/restore`、`/api/backup/snapshots/{id}` | 恢复/删除快照（仅 `admin`） |
| GET | `/api/devices/{id}/state-logs` | 状态日志 |
| GET | `/api/devices/{id}/history?capability=` | 能力历史曲线 |
| GET/POST | `/api/scenes`、`/api/scenes/{id}/run` | 场景列表、执行（需 `control`） |
| GET | `/api/env/latest`、`/api/env/history` | 环境数据 |
| POST | `/api/env/simulate` | 注入环境（需 `edit`，演示 E1） |
| GET/PUT | `/api/automations` | 自动规则与开关（切换需 `edit`） |
| GET/PUT | `/api/settings` | 温控/环境配置，热更新（修改需 `edit`） |
| GET | `/api/nl/intents` | HA 风格意图注册表（名称/服务/领域/valueKey） |
| POST | `/api/nl/parse`、`/api/nl/execute` | 自然语言解析/执行（执行需 `control`，危险操作返回 `confirmationToken`，白名单见 `ASSIST_ALLOWED_TYPES`） |
| GET | `/api/assist/aliases` | 设备完整名/短名别名、房间、类型与实体 ID |
| GET/POST | `/api/assist/conversations` | 列出/创建 Assist 对话 |
| GET | `/api/assist/conversations/{id}` | 对话详情与消息历史 |
| POST | `/api/assist/conversations/{id}/messages` | 追加消息并使用多轮上下文解析 |
| WS | `/ws/state?token=` | 设备状态、环境、场景进度推送；支持 `get_states` / `subscribe_events`（`state_changed`） |

完整 Schema 见 `http://localhost:8000/docs`。

---

## 6. 演示路径（答辩 3~5 分钟）

1. 登录 → 「全景首页」查看 3D 全景、当前日期、时间、天气状态与湿度，点击房间或设备演示控制。
2. 「户型编辑」：拖墙、放一台空调/灯/窗帘，拖动后右上角显示「已同步」。
3. 切到 3D：同一份数据实时投影；默认实体墙体，底部「透视墙体」可切换查看室内家具。
4. 「设备中心」：开关灯、调亮度/目标温度，观察状态与最近上报时间变化；点击「查看历史曲线」。
5. 自然语言输入“把客厅空调调到26度”，展示解析结果与执行。
6. 「智能联动 → 一键场景」执行“回家模式”，展示逐步骤进度与温控依据；再演示“观影模式”“晨起模式”。
7. 「实体」查看 `climate.ac_1`、`sensor.ac_1_current_temp` 等实体，进入详情页切换灯/调温度，观察属性、历史、统计与 MQTT 主题。
8. 「更多 → 日志」查看实体状态、场景和自动化的统一时间线。
9. 用 `mosquitto_pub` 向 `smarthome/light.light_1/set` 发布命令，页面与 MQTT 状态同步变化。
10. 「智能联动 → 自动化」手动运行“傍晚自动合帘”，查看 trace；等待高温规则触发，观察空调自动开启。
11. 「更多 → 环境」注入湿度 80%，等待高湿自动除湿规则触发；再手动关掉除湿机，说明接管让位。
12. 「更多 → 设置」修改夏季舒适区间 → 立即生效；注册一个“加湿器”类型 → 侧边栏自动出现，无需改前端代码。
13. 管理员在「更多 → 设置 → 配置备份与恢复」创建快照、导出 JSON，再上传恢复，观察设备/场景/自动化恢复。

---

## 7. 测试

```bash
cd backend
.venv\Scripts\pytest -q
```

- `tests/test_comfort.py`：夏/冬/过渡季、湿度修正、滞回边界
- `tests/test_capabilities.py`：能力校验（类型、范围、只读）
- `tests/test_nl.py`：关键词降级解析、模糊指令确认
- `tests/test_nl_safety.py`：危险操作确认令牌（绑定用户/文本/设备、篡改与过期）、白名单拦截与 `assist.blocked/confirmed` 审计
- `tests/test_entities.py`：设备→实体映射、服务调用转换
- `tests/test_mqtt_discovery.py`：HA Discovery 报文
- `tests/test_discovery_import.py`：外部 discovery 主题解析、模板状态提取、导入幂等
- `tests/test_availability.py`：availability/LWT 解析、心跳超时、外部设备离线与恢复
- `tests/test_integrations.py`：MQTT 状态/主题接口、重连与重发布权限及离线行为
- `tests/test_webhook.py`：webhook 触发、payload 模板渲染、无匹配与纯文本请求
- `tests/test_sun_templates.py`：日出日落计算、sun 触发器窗口/偏移、states/attr/is_state 模板、变量与模板条件
- `tests/test_automation_engine.py`：trigger/condition 评估（含 MQTT 触发器）、失败重试与退避策略
- `tests/test_api.py`：登录、户型、设备、场景、实体与自动化冒烟；运行历史、重试状态、通知中心与审计查询
- `tests/test_permissions.py`：admin/member/guest 权限矩阵、访客只读、成员编辑与管理员专属审计/MQTT 操作
- `tests/test_api_tokens.py`：长期 Token 创建/列表/撤销、最近使用时间、越权隔离、角色继承与失效后 401
- `tests/test_login_guard.py`：失败计数/锁定/自动解锁、滑动窗口、IP 限流、429 + Retry-After 与审计记录
- `tests/test_backup.py`：配置导出脱敏、快照创建/恢复/删除、无效备份校验与快照保留策略
- `tests/test_health.py`：`/api/health` 数据库/WS/MQTT/自动化指标、队列计数与 degraded 原因汇总
- `tests/test_ha_states.py`：`/api/states` HA 状态字段/筛选/鉴权、WS `get_states`、`state_changed` 订阅事件与订阅隔离
- `tests/test_services.py`：服务注册表字段/selector、实体/设备/区域目标、服务数据与目标校验、访客 403
- `tests/test_config_registry.py`：区域/设备/实体注册表字段、区域与平台关联、`diagnostic` 分类、筛选与鉴权
- `tests/test_intents.py`：意图注册表接口、HA 服务映射、关键词解析 `hassIntent` 注记与 serviceData
- `tests/test_assist.py`：对话创建/列表/消息历史、多轮房间/设备上下文复用、全局指令不继承上下文与用户隔离
- `tests/test_disambiguation.py`：别名派生、最长别名优先、房间/设备多目标消歧、候选列表与对话 resolution

前端测试（可视化自动化编辑器单元测试 + 浏览器表单流程）：

```bash
cd frontend
npm run test:unit
npx playwright test tests/automation-editor.spec.ts
```

- `tests/unit/automationDraft.test.js`：表单 draft ↔ 引擎 JSON 转换、校验、高级模式回退
- `tests/unit/dashboardLayout.test.js`：Dashboard 区块归一化、显隐切换、拖拽重排与排序边界；实体卡片 hidden/order 归一化、显隐、排序与渲染过滤
- `tests/unit/permissions.test.js`：角色权限矩阵、API 权限回退与角色标签
- `tests/unit/speech.test.js`：语音识别构造器探测、final/interim 结果合并、ASR 标点归一化与错误码文案
- `tests/unit/pcm.test.js`：本地录音回退的 16kHz 单声道 WAV 编码、重采样、声道混合与 30 秒截断
- `tests/unit/haTokens.test.js`：实体状态 tone 映射、unknown/unavailable 区分与密度 tokens
- `tests/unit/registry.test.js`：注册表实体与 HA 状态合并、缺省状态、区域分组
- `tests/automation-editor.spec.ts`：模拟 API，验证可视化表单提交、必填校验与运行历史/重试展示
- `tests/assist-voice.spec.ts`：模拟 Web Speech 与 Assist API，验证识别后自动发送、TTS 播报、多轮上下文与不支持时的文字降级
- `tests/nl-safety.spec.ts`：模拟 API，验证危险指令确认面板、令牌随文本失效、确认后执行以及白名单拦截提示
- `tests/notification-center.spec.ts`：模拟 API，验证通知持久化列表、未读角标、单条/全部已读
- `tests/audit.spec.ts`：模拟 API，验证审计筛选条件、结果数量和详情展开
- `tests/dashboard-layout.spec.ts`：模拟 API，验证布局读取、区块显隐/箭头排序、拖拽手柄排序与保存载荷
- `tests/mobile-layout.spec.ts`：390×844 手机视口模拟 API，验证两列指标、单列实体卡、无横向溢出与布局面板可用
- `tests/role-access.spec.ts`：模拟 API，验证访客只读/成员可控制/管理员审计导航与角色徽标
- `tests/settings-backup.spec.ts`：模拟 API，验证管理员导出下载、创建/恢复/删除快照与上传 JSON 恢复
- `tests/render-3d.spec.ts`：验证户型编辑页仅保留 2D 画布、无 3D 视图切换，家具方块显示放大的中文名称且不出现英文缩写
- `tests/view3d.spec.ts`：模拟户型/设备接口，验证正上方俯视、房间悬停筛选、设备面板与电源命令，且不会发起户型保存
- `tests/ha-entity-cards.spec.ts`：模拟真实 `/api/entities` 响应，验证实体页共享卡片/状态色/密度/列表切换与 Dashboard 磁贴状态切换
- `tests/ha-more-info.spec.ts`：模拟实体详情/历史/命令接口，验证弹窗不跳页、快捷动作、遮罩与 ESC 关闭、传感器曲线和 Dashboard 磁贴入口
- `tests/ha-registry-pages.spec.ts`：模拟注册表/状态接口，验证区域聚合、设备详情、实体 MoreInfo 入口与实体详情复用
- `tests/ha-service-call.spec.ts`：模拟服务注册表与调用响应，验证字段生成、实体/设备目标、成功/失败状态与详情页入口
- `tests/ha-dashboard-cards.spec.ts`：模拟布局/实体接口，验证卡片隐藏/排序持久化与下次加载应用
- `tests/ha-command-palette.spec.ts`：模拟实体接口，验证 Ctrl+K、页面/实体搜索、箭头选择、回车跳转与 Esc 关闭
- `tests/editor-session.ts`：旧版编辑器用例的登录鉴权与 API mock 公共助手
- `tests/collision-dependency.spec.ts`：碰撞引擎阻止家具重叠、门贴墙指示与移动墙体联动
- `tests/editor-edge-cases.spec.ts`：2D 户型重建、家具/门窗放置、保存与 2D 交互稳定性
- `tests/full-house-flow.spec.ts`：完整建房流程、选择/删除/撤销重做、墙体绘制不重复与无控制台错误
- `tests/perfect-house.spec.ts`：L/T 形墙体、门窗吸附、墙体移动/删除联动与家具防重叠

前端 Home3D 原有 Playwright 用例与新增门禁用例现均可直接运行；`openEditor` 助手统一处理登录态与 `/api/*` mock。

---

## 8. 上游来源与许可

本项目前端基于 [`lohith9/Home_View`](https://github.com/lohith9/Home_View)（Home3D）二次开发，锁定 commit `392bb92cbb5cf13a673795193aadb5e9c62b5bfe`。

- 上游仓库当前未包含 LICENSE 文件。课程作业中保留原项目名称与来源说明，仅用于学习与课程设计，不主张对上游引擎的原创性。
- 具体改造点与来源声明见 `docs/UPSTREAM.md`；如需商用或再分发，请先联系上游作者确认许可。
- 视觉设计令牌参考 [ruiqichenbiec/design-systems](https://github.com/ruiqichenbiec/design-systems) 的 Lens 体系（MIT License，© 2026 DayDreamInAReverie），采用其 60/30/10 光感配色、玻璃表面与弹性交互原则；未直接复用其 WebGL 渲染器源码。

---

## 9. 最终验收

- 路线图 H1–H6、H7.1–H7.8 与 H8.1–H8.4 完成
- 后端 111 passed；前端单元 39 passed；全量 E2E 48 passed
- 第 13 周检查二（可运行版本1）已通过：设备控制、状态同步、控制面板与 3D 全景；报告见 `docs/week13/`
- Docker Compose 四服务健康，`/api/health` 无 degraded 原因
- 完整记录见 [docs/ACCEPTANCE.md](docs/ACCEPTANCE.md)



