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
- **批量导入导出**：`FloorplanService.export_objects / import_objects` 与投影共用同一套校验；导入按 `merge/replace` 处理，`replace` 只保留墙体与门窗，整个过程只推进一个 revision。
- **状态**：`devices.state` 由服务端维护；前端 `useDeviceStore` 只是 WebSocket 投影，不本地裁决。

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

- 规则按 `priority` 降序执行：高湿（90）> 光线不足（60）> 无人关闭（40）。
- 冲突按 **房间 + 设备组** 仲裁（同一房间的空调开关/温度/风速同属 `hvac`），高优先级规则接管后，低优先级规则对同组设备的动作标记 skipped；同一条规则内部的多步动作不会互相拦截。
- `cooldown_s` 防止短时间内重复触发；`empty_for_s` 由最近采样回溯计算「连续无人秒数」，避免刚离开就关空调。
- 用户手动操作写入 `device_overrides.until`，自动规则命中时标记 skipped，理由回传前端。
- 每次自动决策写 `audit_logs`（`automation.decision`），通过 `GET /api/automations/decisions` 暴露给「环境」页，回答「哪条规则、什么优先级、动了谁、为什么跳过」。场景同样支持 `condition`，不满足时 `SceneRun.status = skipped` 并记录原因。

## 6. E3 解析降级

```
LLM（可选，OpenAI 兼容） → 结构化校验 → 白名单 → 危险操作二次确认
        ↓ 超时/未配置/解析失败
关键词解析器（房间词典 + 设备词典 + 数值/动作规则） → 同一四元组
```

解析结果统一为 `{room, type, capability, value}`，执行前按房间/类型查设备；`所有/全部` 指令返回 `requiresConfirmation`，前端二次确认后再执行。

## 7. 事务边界

- `FloorplanService.save`：校验 → 同步投影 → 更新 revision → 审计 → commit。
- `CommandService.execute`：命令 + 状态 + 日志 + 审计在同一 session；调用方可选择 `commit=False` 由场景执行器逐步提交。
- 场景执行器每步提交，失败不阻断后续步骤，最终状态为 `ok / partial / failed`。
