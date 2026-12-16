# Home Assistant 级推进路线图

本文件是无人值守推进的 backlog。每个任务完成后必须：实现 → 测试 → 更新文档 → 提交 → 推送 `main`，保持主分支可运行。

状态：`[x]` 已完成 · `[~]` 进行中 · `[ ]` 待做

## H1 互操作 / 设备接入

- [x] H1.1 MQTT Discovery：为 light/switch/sensor/binary_sensor/cover/climate/humidifier/media_player 发布 `homeassistant/.../config`
- [x] H1.2 HA 命令报文：支持 ON/OFF、JSON light、cover OPEN/CLOSE/set_position、climate 分主题命令、humidifier、media_player
- [x] H1.3 MQTT 用户名/密码 + ACL（容器启动时生成密码文件）
- [x] H1.3b MQTT TLS listener / 客户端证书（8883 + 自动 CA）
- [x] H1.4 外部发现导入：订阅外部 `homeassistant/+/+/config`，自动创建设备/实体
- [x] H1.5 设备可用性：LWT、心跳、离线超时与重连状态
- [x] H1.6 集成管理页：MQTT 状态、主题、重新发布发现、手动重连

## H2 自动化引擎

- [x] H2.1 数据模型：`automations` / `automation_runs`（trigger、conditions、actions、mode、trace）
- [x] H2.2 触发器：state、numeric_state（above/below/for）、time
- [x] H2.3 条件：state、numeric_state、time、and/or/not
- [x] H2.4 动作：service、delay、多实体目标、逐动作 trace
- [x] H2.5 前端：自动化列表、启用/停用、手动运行、trace 面板、JSON 新增
- [x] H2.6 执行状态接口：`/api/automation/status`（lastTick、pending、running）
- [x] H2.7 高级动作：choose 条件分支、repeat 重复、notification 通知
- [x] H2.8 scene / parallel 动作、MQTT 触发器
- [x] H2.8b webhook / sun 触发器、模板变量
- [x] H2.9 模板与变量：`{{ states('sensor.x') }}`、action variables
- [x] H2.10 自动化编辑器：可视化表单替代 JSON textarea
- [x] H2.11 运行历史与失败重试策略

## H3 可观测性 / 历史

- [x] H3.1 实体统计 API：min/max/mean/last、5 分钟/小时/天分桶
- [x] H3.2 Logbook：按时间聚合实体/设备/场景/自动化事件
- [x] H3.3 历史保留策略：`HISTORY_RETENTION_DAYS` + 定时清理任务
- [x] H3.4 通知中心：WS toast + 持久化历史、未读状态与筛选
- [x] H3.5 审计日志查询页

## H4 仪表盘

- [x] H4.1 Dashboard 数据模型：区块顺序与显隐持久化
- [x] H4.2 实体卡片：灯/温控/窗帘/传感器/媒体/开关
- [x] H4.3 区域总览：按房间聚合状态、快捷场景、自动化摘要
- [x] H4.4 可拖拽布局与保存
- [x] H4.5 移动端布局

## H5 安全 / 运维

- [x] H5.1 用户与角色：管理员/成员/访客权限矩阵
- [x] H5.2 API Token / 长期访问令牌
- [x] H5.3 登录限流、失败锁定、审计
- [x] H5.4 配置备份/恢复（导出 JSON、定时快照）
- [x] H5.5 健康检查与指标：`/api/health` 扩展、队列/WS/MQTT 指标

## H6 Assist / 语音

- [x] H6.1 意图注册表：`HassTurnOn`、`HassTurnOff`、`HassSetTemperature` 等
- [x] H6.2 对话 API 与多轮上下文
- [x] H6.3 实体别名与房间/设备消歧
- [x] H6.4 语音前端（浏览器 Web Speech / 可选 Whisper）
- [x] H6.5 危险操作确认与白名单

## 当前迭代

已完成：

- 实体模型（Area → Device → Entity）与 67 个实体
- 实体详情页、设备实体标签、实体历史
- Mosquitto + 自定义 MQTT 主题 + HA Discovery（22 个 discovery 主题）
- 自动化引擎 v1：trigger/condition/action + trace + 手动运行
- 高级动作：choose / repeat / notification / scene
- 实体统计 API + 详情页统计卡片
- Logbook 统一时间线
- MQTT 用户名/密码 + ACL + TLS 8883
- 历史保留定时清理
- 概览 Dashboard：区域实体卡片、快捷场景、自动化摘要
- MQTT 触发器、parallel 动作、通知 toast
- 外部 HA Discovery 导入：自动创建设备/实体并同步状态
- 设备可用性：桥 LWT/心跳、外部设备 availability 订阅、离线超时与自动恢复
- 集成管理页：MQTT 状态/主题总览、手动重连、重新发布 Discovery
- 自动化 webhook / sun 触发器与 `trigger.payload` 模板变量
- 自动化模板增强：`states()` / `state_attr()` / `is_state()`、模板条件与 action variables
- 自动化可视化编辑器：表单化 trigger/condition/action、实体补全、校验与高级 JSON 回退
- 自动化运行历史面板与失败重试：整段动作线性退避重试、trace 重试标记、`/api/automation/status` 暴露策略
- 通知中心持久化：`notifications` 表、通知历史/未读接口、页面筛选与全部已读、导航未读角标
- 审计日志查询页：`/audit` 时间范围/操作者/动作/目标筛选、详情 JSON 展开、动作下拉接口
- Dashboard 布局持久化：`dashboard_layouts` 表、区块显隐/排序接口与页面配置面板
- Dashboard 拖拽排序：布局面板拖拽手柄重排区块、拖拽高亮/落点提示，保存后立即重排页面；保留上下箭头键盘操作
- Dashboard 移动端布局：≤760px 两列指标、单列实体卡、导航胶囊横向滚动；≤480px 紧凑间距与非溢出布局
- 用户与角色权限矩阵：admin/member/guest 权限数据化、写接口 `require_permission` 强制校验、登录/me 返回 permissions、访客只读 UI 与角色徽标
- 长期 API Token：`api_tokens` 表仅存哈希、创建仅返回一次明文、列表/撤销接口、过期/最近使用时间、按创建者继承角色权限
- 登录防护：用户名+IP 失败锁定、IP 滑动窗口限流、`429 Retry-After`、成功清零，失败/锁定/拦截写入审计
- 配置备份/恢复：`GET /api/backup/export` 导出脱敏 JSON、`POST /api/backup/restore` 覆盖恢复、手动/定时 `config_snapshots` 快照与保留策略、设置页管理员备份面板
- 健康检查与指标：`/api/health` 返回数据库延迟、WS 客户端、MQTT 发布/重连、自动化运行/待触发队列与 degraded 原因
- Assist 意图注册表：`HassTurnOn/HassTurnOff/HassSetTemperature` 等 11 个意图、`/api/nl/intents` 发现接口、解析结果 `hassIntent` 注记
- Assist 对话 API：`conversations` / `conversation_messages` 持久化、`POST /api/assist/conversations/{id}/messages` 多轮上下文复用、全局指令上下文隔离、按用户隔离
- 实体别名与消歧：`/api/assist/aliases` 派生完整名/房间前缀短名、最长别名优先、多目标返回候选房间/设备、`/api/nl/execute` 与对话 resolution 统一复用
- 语音前端：`/assist` 页面接入浏览器 Web Speech（`zh-CN`、实时 interim、final 自动发送）、文字降级与错误提示、`speechSynthesis` 回复播报、对话多轮上下文与 `hassIntent` 展示
- 危险操作确认与白名单：HMAC 确认令牌绑定用户/文本/设备、`ASSIST_ALLOWED_TYPES` 设备类型白名单、`ASSIST_CONFIRM_TYPES` 高危类型、`assist.blocked/confirmed` 审计、设备中心确认面板与拦截提示
- HA 状态契约：`GET /api/states` 输出 `entity_id/state/attributes/last_changed/last_reported/context`；`/ws/state` 支持 `get_states`、`subscribe_events` / `unsubscribe_events`，实体状态变化广播 `state_changed` 事件（旧/新状态）
- HA 服务注册表：`GET /api/services` 输出 6 个领域/服务/字段/selector；`POST /api/services/{domain}/{service}` 解析 entity/device/area 目标并复用实体命令链执行，返回逐实体结果与变更状态
- HA 注册表视图：`GET /api/config/areas|devices|entities` 输出 `area_id/device_id/platform/unique_id/entity_category` 等字段，支持领域/区域/设备/平台筛选，传感器附属实体标记 `diagnostic`
- HA 共享卡片：`EntityCard`（卡片/磁贴）、`EntityRow`、`AreaCard` + 状态色/密度 tokens；Dashboard 与实体列表统一接入，实体页新增卡片/列表视图与标准/紧凑密度切换
- MoreInfo 弹窗：实体卡片/磁贴点击打开、状态与属性、数值历史 Sparkline、快捷动作复用实体控件；遮罩/ESC/关闭按钮退出，弹窗内可跳转完整详情
- 区域实体合并页：`/entities` 按区域聚合设备/实体/运行中统计、设备入口、实体 MoreInfo，旧 `/areas` 自动重定向、`/devices/:deviceId` 设备详情（平台/型号/identifiers/实体）；实体详情复用共享 MoreInfo 控件与属性
- Service Call 对话框：服务/目标选择、按 selector 生成参数、pending/success/error 状态与逐实体结果；实体卡片扳手入口与实体详情页接入
- 仪表盘卡片编辑：布局面板显示/隐藏实体卡片、上下箭头排序，`cards.hidden/order` 随布局保存并即时生效
- 命令面板：`Ctrl/Cmd+K` 搜索中文页面与实体，↑↓/Enter/Esc 键盘导航，回车跳转页面或实体详情
- 102 个后端测试、39 个前端单元测试、36 个门禁 Playwright 用例、前端 lint/build 通过
- 简化导航：场景与自动化合并为 `/linkage`「智能联动」页（页签切换一键场景/自动化），日志/通知/审计/环境/集成/设置收进「更多」菜单，主导航只保留 7 个高频入口
- 登录后全景首页：`/view3d` 作为默认落地页，顶部实时显示日期、时间、天气状态与湿度，3D 全景为主体视图
- Lens 光感设计系统：学习 design-systems 项目（MIT）的 Lens 体系，采用「基础版 base」配色 60% `#cfdeed` 雾蓝背景 / 30% `#e3edf7` + 白色玻璃表面 / 10% `#2f9e6a` 薄荷绿强调色，统一玻璃卡片、圆角、细线阴影与弹性交互；3D 场景同步提亮
- Lens 组件抄写：按 Lens 组件板复刻按钮、圆形图标按钮、拨动开关、选择胶囊/页签、进度条、状态选择块与凹陷选项，统一应用在导航、实体切换、联动页签、开关和概览进度条；不实现 WebGL 背景、指针折射、涟漪等动态层
- 概览仪表盘升级：水表、电表、WiFi、温度、湿度 5 张带图计量卡（柱状/面积/折线/环形仪表/舒适区间），今日能源分布流向图，房间环境与设备功率 2 张紧凑实时表；保留原有快捷场景、实体卡片、自动化摘要与布局编辑
- 户型编辑 2D 优化：移除 3D 视图切换与 `Canvas3D`；家具方块去掉英文缩写，改为 13–22px 自适应中文名称（超小设备用单字中文提示）

## H7 HA 体感对齐

目标：不 fork Home Assistant Core 或 Frontend，不引入 Lit；在现有 React + FastAPI 上实现一层 HA 兼容契约和交互组件，让信息架构、卡片、弹窗、服务调用和编辑体验先接近 HA。

约束：

- 每个任务只做一个最小闭环：实现 → 后端测试/前端测试 → 文档 → commit → push。
- 新增 HA 兼容 API 时保留现有接口，不破坏 F1–F5、E1/E3 和现有页面。
- 前端继续使用 React，不引入 HA 前端源码；借鉴交互模式与数据结构。
- 界面中文、桌面优先；新增交互要有加载、成功、失败反馈。
- 每个任务完成后更新 `docs/ROADMAP.md` 与相关说明。

- [x] H7.1 HA 状态契约：`GET /api/states` 返回 `entity_id/state/attributes/last_changed/last_reported/context`；WebSocket 支持 `get_states` 与 `subscribe_events`（`state_changed`），复用现有实体状态数据
- [x] H7.2 服务注册表：`GET /api/services` 返回 domain/service/fields/selector；`POST /api/services/{domain}/{service}` 支持 `target`（entity/device/area）与 `data`，复用现有 EntityService，返回执行结果
- [x] H7.3 注册表视图：`GET /api/config/areas`、`/devices`、`/entities`，返回 `id/name/area_id/device_id/platform/unique_id/entity_category/disabled_by/hidden_by` 等 HA 字段
- [x] H7.4 前端 HA 设计变量与共享卡片：新增 `EntityCard`、`EntityRow`、`AreaCard` 和状态色/图标/密度 tokens，接入 Dashboard 与实体列表
- [x] H7.5 MoreInfoDialog：点击实体卡片打开弹窗，展示状态、属性、历史曲线与快捷动作；支持遮罩/ESC 关闭，不跳页
- [x] H7.6 区域实体合并页与设备详情：`/entities` 聚合区域设备/实体并提供 MoreInfo，旧 `/areas` 重定向，`/devices/:deviceId` 设备详情；导航保持中文
- [x] H7.7 Service Call 对话框：服务选择、目标选择、按 schema 生成字段、执行状态 pending/success/error；接入实体卡片和详情页
- [x] H7.8 仪表盘编辑与命令面板：HA 卡片添加/隐藏/排序并保存；`Ctrl/Cmd + K` 搜索实体和页面，回车跳转

## H8 2.5D 全景展示

- [x] H8.1 只读 3D 全景页：`/view3d` 透视相机从户型中心正上方垂直俯视、仅一个固定视角、实心墙体、按闭合墙体空间生成地板注解与分房间地面材质、房间区块悬停名称/地板类型、点击房间筛选设备、隐藏灯具并以房间明暗表达开关状态、设备状态/控制，禁止家具拖拽和户型保存
- [x] H8.2 灰白黑现代主题、设备快捷菜单、家具细节增强与路由懒加载性能优化
- [x] H8.3 演示户型按用户调整后的不规则 168㎡ 布局固化：设备平台、次卧1、餐厅、厨房、双卫、主卧、客厅、玄关、次卧2 和阳台；11 个区域、88 件家具、38 台设备
- [x] H8.4 3D 全景性能优化与 Benchmark：合并地板/遮罩/墙体、关闭全景后处理、按需渲染，1600×1000 下达到 60 FPS，结果见 `docs/benchmark-view3d.md`

## 验收口径

- 每项任务必须有自动化测试或可复现的 API/浏览器验证
- 不破坏已有 F1–F5、E1/E3 演示路径
- `docker compose up -d --build` 后四个服务健康
- 文档、README、API 说明同步更新

