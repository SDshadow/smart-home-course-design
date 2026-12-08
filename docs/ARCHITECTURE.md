# 架构设计说明

## 1. 分层与依赖

```mermaid
flowchart TB
    subgraph L1[展示层]
        FE[React 19 / Home3D / 设备面板 / 场景页]
        API[FastAPI Routes / DTO / 鉴权]
    end
    subgraph L2[策略层]
        COMFORT[温控模型 comfort.py]
        PLAN[场景计划 planner.py]
        AUTO[自动化 automation_service.py]
        NL[自然语言 nl.py]
        SCENE[场景编排 scene_service.py]
    end
    subgraph L3[控制层]
        CMD[命令链路 commands.py]
        EXEC[执行器 executor.py]
        FP[户型服务 floorplan.py]
    end
    subgraph L4[设备层]
        CAP[能力校验 capabilities.py]
        ADP[模拟适配器 adapter.py]
        SIM[环境/设备模拟器 simulator.py]
    end
    subgraph L5[数据层]
        REPO[Repository]
        DB[(PostgreSQL / SQLite)]
    end

    FE --> API
    API --> SCENE
    API --> COMFORT
    API --> NL
    SCENE --> PLAN
    SCENE --> EXEC
    AUTO --> PLAN
    AUTO --> EXEC
    EXEC --> CMD
    CMD --> CAP
    CMD --> ADP
    SIM --> REPO
    PLAN --> COMFORT
    API --> FP
    FP --> REPO
    CMD --> REPO
    REPO --> DB
```

依赖方向：展示 → 策略 → 控制 → 设备；数据层以 Repository 接口被各层依赖。策略层不直接操作 SQL，控制层不写业务规则，设备层不感知房间/用户。

## 2. 单一数据源

- **几何**：`floorplans.data` 是 Home3D 文档的唯一真源（`{version, objects[]}`，厘米）。
- **投影**：每次保存在同一事务内同步 `furniture` 行与 `devices` 行；删除图元级联删除设备。
- **状态**：`devices.state` 由服务端维护；前端 `useDeviceStore` 只是 WebSocket 投影，不本地裁决。

### 2.1 3D 渲染管线

- `Canvas3D.jsx` 负责相机、灯光、地面与墙体；渲染器使用 AgX tone mapping、PCF 阴影，`dpr` 上限 1.6。
- `SceneEnvironment.jsx` 用 drei `Environment` + `Lightformer` 在运行时烘 PMREM 环境贴图，形成暖色黄昏 IBL，不依赖 HDR 文件或网络。
- `SceneEffects.jsx` 通过 `@react-three/postprocessing` 组合 N8AO、Bloom 与 Vignette；AO 使用半分辨率与深度去噪，灯具与屏幕只在高亮区域泛光。
- `utils/proceduralTextures.js` 用 Canvas 生成木地板、木纹、织物、石材、石膏和地毯的 albedo / roughness / bump 贴图，模块级缓存，颜色由家具自身颜色调制。
- `FurnitureModels3D.jsx` 通过 `SurfaceKindContext` 把家具类型映射到 fabric / wood / stone / metal / ceramic / painted 材质预设；`gradeColor()` 降低用户选色的饱和度，避免塑料感。
- 地面木纹、墙体石膏、地毯织物、布艺与木作共用同一套贴图资产，拖拽、选中、2D/3D 切换逻辑不变。

## 3. 命令链路

```mermaid
sequenceDiagram
    participant UI as 前端
    participant API as FastAPI
    participant CMD as CommandService
    participant DEV as 模拟适配器
    participant WS as WebSocket
    participant DB as 数据库

    UI->>API: POST /api/devices/{id}/commands
    API->>CMD: execute(capability, value, requestId)
    CMD->>CMD: 能力元数据校验
    CMD->>DB: commands(pending)
    loop 最多 1+retries 次
        CMD->>DEV: execute()
        DEV-->>CMD: 新状态 / 超时 / 失败
    end
    CMD->>DB: devices.state + state_logs + commands(ok/failed/timeout)
    CMD->>WS: device.state / command.result
    CMD-->>API: 命令结果
    API-->>UI: status + state
```

- `requestId` 幂等：重复提交直接返回已有命令。
- 超时 3s、重试 2 次；离线设备直接失败不重试。
- 手动命令写 `device_overrides`，自动规则在 TTL 内跳过该设备。

## 4. 温控与滞回

```mermaid
flowchart LR
    A[月份/室外温度] --> B{季节}
    B -->|夏| C[舒适区间 24~28]
    B -->|冬| D[舒适区间 18~22]
    B -->|过渡| E{室外 16~26}
    E -->|是| F[建议自然通风]
    E -->|否| C
    C --> G[湿度修正 + clamp]
    D --> G
    G --> H[目标温度]
    H --> I{室内温度}
    I -->|> 目标+0.5| J[制冷]
    I -->|< 目标-0.5| K[停止/制热]
    I -->|带内| L[维持]
```

参数存于 `app_settings.comfort`，可在设置页热更新。

## 5. E1 冲突与接管

- 规则按 `priority` 降序执行：高湿（90）> 光线不足（60）> 无人关灯（40）。
- 同一轮执行中以 `(deviceId, capability)` 去重，低优先级规则不会覆盖高优先级结果。
- `cooldown_s` 防止短时间内重复触发。
- 用户手动操作写入 `device_overrides.until`，自动规则命中时标记 skipped，理由回传前端。

## 6. E3 解析降级

```
LLM（可选，OpenAI 兼容） → 结构化校验 → 白名单 → 危险操作二次确认
        ↓ 超时/未配置/解析失败
关键词解析器（房间词典 + 设备词典 + 数值/动作规则） → 同一四元组
```

解析结果统一为 `{room, type, capability, value}`，执行前按房间/类型查设备；`所有/全部` 指令返回 `requiresConfirmation`，前端二次确认后再执行。

- `app/strategy/intents.py` 是 Assist 意图注册表：`HassTurnOn` / `HassTurnOff` / `HassSetTemperature` / `HassSetBrightness` / `HassSetHumidity` / `HassSetVolume` / `HassSetPosition` 等，定义 HA 服务、支持领域与 `valueKey`。
- `resolve_intent(capability, value, type, room)` 把现有四元组映射为 `hassIntent`，包含 `name/service/domain/serviceData/slots`；关键词与 LLM 两条解析路径都会注记。
- `GET /api/nl/intents` 返回注册表，供前端或外部客户端发现能力；`dangerous` 标记为后续危险操作确认（H6.5）预留统一入口。
- `app/strategy/dialogue.py` 提供 Assist 对话：`conversations.context` 保存最近的 `room/type/capability/value/intent`，`conversation_messages` 保存 user/assistant 消息与解析 payload。
- 上下文合并只补全缺失的 `room/type`；文本包含“所有/全部”时跳过继承，保持多设备确认语义。
- `POST /api/assist/conversations/{id}/messages` 返回 `reply/parsed/usedContext/followUp/context`，对话按 `home_id + user_id` 隔离；消息记录复用现有 `iso` 序列化风格。
- `app/strategy/disambiguation.py` 派生实体别名：完整设备名 + 去掉房间前缀的短名（至少 2 字），匹配时最长别名优先，避免“客厅主灯”与“主灯”互相误伤。
- `resolve_targets()` 先按别名匹配，再回退到 `room/type` 过滤；多个目标且未说“所有/全部”时返回 `requiresDisambiguation`、`candidates`、`rooms`，由 `/api/nl/execute` 与对话 `resolution` 共同使用。
- `GET /api/assist/aliases` 暴露别名清单，便于语音前端展示可操作设备。
- 语音前端 `pages/Assist.jsx` 通过 `hooks/useSpeechRecognition.js` 调用浏览器 Web Speech，`utils/speech.js` 负责构造器探测、final/interim 结果合并、标点归一化与错误码文案；识别结果写入对话消息，回复可用 speechSynthesis 播报。语音页面只做输入与对话展示，设备执行统一走 `/api/nl/execute` 的白名单与确认令牌。
- `app/strategy/safety.py` 实现 Assist 安全策略：`evaluate_targets()` 依据 `ASSIST_ALLOWED_TYPES` 过滤设备类型，并对全局指令与 `ASSIST_CONFIRM_TYPES` 标注危险原因；`issue_confirmation()` / `verify_confirmation()` 使用 HMAC 令牌绑定操作者、规范化文本和设备 ID，默认 120 秒过期。`POST /api/nl/execute` 在解析与消歧后先查白名单，再校验令牌，拦截与确认分别写入 `assist.blocked` / `assist.confirmed` 审计。

## 7. 事务边界

- `FloorplanService.save`：校验 → 同步投影 → 更新 revision → 审计 → commit。
- `CommandService.execute`：命令 + 状态 + 日志 + 审计在同一 session；调用方可选择 `commit=False` 由场景执行器逐步提交。
- 场景执行器每步提交，失败不阻断后续步骤，最终状态为 `ok / partial / failed`。

## 8. 实体模型

```mermaid
flowchart LR
    A[Area 房间] --> D[Device 设备实例]
    D --> E1[Entity climate.ac_1]
    D --> E2[Entity sensor.ac_1_current_temp]
    D --> E3[Entity sensor.ac_1_humidity]
    E1 --> H[(entity_state_logs)]
    E2 --> H
    E3 --> H
```

- `devices.state` 仍是编辑器使用的聚合状态。
- `entities` 是控制、历史、自动化和 MQTT 使用的规范状态。
- `app/device/entity_model.py` 负责纯映射；`app/data/entities.py` 负责持久化；`app/control/entities.py` 负责服务调用。
- 每次设备状态变化都会同步实体：状态变化写 `entity_state_logs`，属性变化更新 `last_reported`。

## 9. MQTT 接入

```mermaid
sequenceDiagram
    participant M as MQTT Client
    participant B as Mosquitto
    participant G as MqttBridge
    participant E as EntityService
    participant C as CommandService

    M->>B: publish smarthome/light.light_1/set
    B->>G: on_message
    G->>E: command(entity_id, service, data)
    E->>C: capability command
    C->>C: 校验 / 执行 / 写状态
    C-->>G: 更新后的 Entity
    G->>B: publish .../state (retained)
    B-->>M: state
```

- 主题前缀可配置（`MQTT_BASE_TOPIC`），默认 `smarthome`。
- Broker 默认启用用户名/密码 + ACL（`MQTT_USERNAME` / `MQTT_PASSWORD`），不再允许匿名连接。
- 认证信息由容器启动脚本生成到 `/tmp/mosquitto`，不写入镜像或仓库。
- 客户端 TLS 参数已支持（`MQTT_TLS` / `MQTT_CA_CERT` / `MQTT_CERTFILE` / `MQTT_KEYFILE`）。
- Compose 默认启用 TLS listener 8883；CA 与服务器证书由一次性 `mqtt-certs` 容器生成到 `mqtt-certs` volume，后端以 `/certs/ca.crt` 校验。
- `MqttBridge` 在独立线程运行 paho-mqtt，通过 `run_coroutine_threadsafe` 把命令投递回 asyncio 事件循环。
- Broker 不可用时只记录错误，不阻塞应用启动；模拟器与 WebSocket 继续工作。
- MQTT 状态与页面/WS 状态同源，均来自实体同步。
- 外部发现导入（`MQTT_DISCOVERY_IMPORT`，默认开启）：订阅 `homeassistant/+/+/config` 与四段式主题，忽略自身 `smart_home` 节点；`app/device/discovery.py` 负责纯解析，`app/data/discovery_import.py` 以 `device.identifiers` 聚合并幂等写入 `devices(type_key=external)` / `entities`。
- 导入实体的 `state_topic` 会被动态订阅，状态变化经 `derive_state`（支持 `value_json` 与 ON/OFF 模板）写回实体和 `entity_state_logs`；重连时从数据库恢复订阅。
- 可用性：桥客户端设置 retained LWT `smarthome/bridge/availability`，连接时发布 `online`、正常停止时发布 `offline`；Discovery 的 `availability` 列表同时引用实体主题与桥主题，`availability_mode=all`。
- 桥每 30s 发布 `smarthome/bridge/heartbeat`；`reconnects/lastConnectedAt/lastDisconnectedAt/lastHeartbeatAt` 通过 `/api/integrations/mqtt/status` 暴露。
- 外部导入设备的 `availability_topic` 被订阅并映射到 `device.online` / `entity.available`；状态消息同时刷新 `reported_at` 作为心跳。
- `app/data/availability.py` 的定时任务只对 `external` 设备执行离线超时（默认 120s），离线/恢复通过 WebSocket `device.availability` 推送，模拟设备不受影响。
- 集成管理：`/api/integrations/mqtt/topics` 返回基础主题、订阅模式与逐实体主题；`POST .../republish` 重发全部发现，`POST .../reconnect` 重建 paho 客户端；前端 `/integrations` 页面每 8 秒轮询状态。

## 10. 自动化引擎

```mermaid
flowchart LR
    T[Trigger<br/>state / numeric_state / time] --> C{Conditions<br/>state / numeric / time / and-or-not}
    C -->|通过| A[Actions<br/>service / delay]
    C -->|不通过| X[忽略]
    A --> R[automation_runs.trace]
```

- `automations`：key、trigger、conditions、actions、enabled、mode、last_triggered
- `automation_runs`：trigger、status、trace、started_at、finished_at
- 引擎每 2 秒读取实体状态并评估触发器；`for` 通过内存中的 `since` 计时
- 支持 MQTT 触发器：`{"platform":"mqtt","topic":"smarthome/trigger/arrive","payload":"home"}`
- 支持 webhook 触发器：`POST /api/webhook/{webhook_id}` 直接匹配并启动 run，请求体写入 `automation_runs.trigger.payload`
- 支持 sun 触发器：`app/strategy/sun.py` 用 NOAA 简化算法计算日出/日落，按 `SUN_LATITUDE/LONGITUDE/TIMEZONE_OFFSET` 配置，支持 `offset`，每天一次
- 动作模板：`app/strategy/templates.py` 递归渲染 `{{ trigger.payload.* }}`、`{{ states('sensor.x') }}`、`state_attr()`、`is_state()` 与常用过滤器，精确占位保留数字/布尔/对象类型
- 动作变量：`variables` 动作更新当前序列的模板上下文；`template` 条件按实体状态求值，不支持任意 Jinja 控制流/算术比较
- `/api/automation/status` 额外返回当天 `sun.sunrise/sunset`
- 支持 `parallel` 并发分支、`scene` 调用场景、`notification` 站内通知
- 执行动作时调用 `EntityService`，逐动作写入 trace；失败标记 `partial`
- `mode=single` 时同一自动化不会并发执行
- `/api/automation/status` 暴露 lastTick、pending、running，便于排障

## 11. 统计与 Logbook

- `GET /api/entities/{id}/statistics`：从 `entity_state_logs` 读取数值状态，按 1–60 分钟分桶，返回 min/max/mean/last/count。
- 实体详情页展示最小值、最大值、平均值和每 5 分钟均值曲线。
- `GET /api/logbook`：聚合实体状态、场景执行、自动化执行三类事件，按时间倒序返回。
- 前端 `/logbook` 支持时间范围、类型筛选和关键字搜索。

## 12. 配置备份与恢复

```mermaid
flowchart LR
    E[GET /api/backup/export] --> X[脱敏 JSON 文档]
    X --> S[(config_snapshots)]
    X --> F[浏览器下载 .json]
    F --> R[POST /api/backup/restore]
    S --> R
    R --> C[清空当前家庭配置]
    C --> M[重新分配主键并重映射 room/furniture 引用]
    M --> Y[sync_all_entities 重建实体]
```

- `app/data/backup.py` 维护 `BACKUP_MODELS`：rooms、furniture_types、floorplans、furniture、devices、scenes、automation_rules、automations、app_settings、dashboard_layouts。
- 导出只包含可迁移配置；用户、密码哈希、API Token、审计、通知、命令与状态历史不在备份中。
- 恢复是覆盖式事务：先删除当前家庭的设备/家具/房间/场景/自动化等依赖，再按外键顺序插入；主键重新分配，`room_id` / `furniture_id` 通过映射表转换，避免跨数据库序列差异。
- 恢复末尾调用 `sync_all_entities`，保证实体与恢复后的设备状态一致。
- `config_snapshots` 保存 `payload/label/kind/created_at`；`snapshot_loop` 按 `BACKUP_SNAPSHOT_INTERVAL_S` 生成 `scheduled` 快照并保留 `BACKUP_SNAPSHOT_RETENTION` 份。
- 所有备份接口仅管理员可调用，导出/恢复/快照增删都会写入审计日志。

## 13. 健康检查与指标

- `GET /api/health` 由 `app/api/routes/health.py` 提供，无需登录，只返回聚合状态，不暴露实体状态、Token 或用户数据。
- 数据库检查执行 `SELECT 1` 并记录耗时；WebSocket 连接数来自 `ConnectionManager`；MQTT 指标来自 `mqtt_bridge.status()`；自动化指标来自 `automation_engine.status()`。
- `summarize_health()` 是纯函数：数据库不可用、MQTT 已启用但未连接、自动化最近 tick 失败时标记 `degraded`，并在 `reasons` 中列出原因。
- `metrics` 覆盖发布数、重连数、导入实体数、自动化运行/待触发数量与 `lastTick`；`queues` 明确暴露自动化待触发、MQTT 待处理触发器与 WS 客户端数量。
- 端点始终返回 HTTP `200`，容器探针或监控系统可依据响应体 `status` 决定是否告警，避免 MQTT 等可选依赖短暂离线导致容器反复重启。

## 14. HA 状态契约

- `app/core/ha_state.py` 提供纯函数 `state_dict()` / `state_changed_payload()`，把 `entities` 投影为 HA `State`：`entity_id`、`state`、`attributes`、`last_changed`、`last_reported`、`context`。
- `GET /api/states` 位于 `app/api/routes/states.py`，需要登录，支持重复 `entity_id` 查询参数；保留 `/api/entities` 的完整业务字段不变。
- `ConnectionManager` 在原有全量广播之外增加按事件类型的订阅表：`subscribe()` / `unsubscribe()` / `broadcast_event()`；`state_changed` 只投递给显式订阅的连接，避免干扰现有前端快照流。
- `/ws/state` 接受 `get_states`、`subscribe_events`、`unsubscribe_events`，沿用 URL `token` 鉴权；旧版 `snapshot` 与设备/环境推送保持不变。
- `sync_device_entities()` 在状态真正变化时捕获旧快照，flush 后广播 `state_changed`；外部 MQTT Discovery 状态写入也复用同一事件格式。
