# 最终验收记录

日期：2026-12-07（最终验收）；2026-12-15（第 13 周检查二复验）

## 路线图完成度

`docs/ROADMAP.md` 中 H1–H6 全部任务、H7.1–H7.8 与 H8.1–H8.4 已完成：

- **H1 集成与设备模型**：实体模型、67 个实体、HA Discovery、MQTT 认证 + ACL + TLS 8883、外部 Discovery 导入、设备可用性、集成管理页
- **H2 自动化引擎**：state / numeric_state / time / mqtt / webhook / sun 触发器；state / numeric / time / template / and / or / not 条件；service / delay / choose / repeat / notification / scene / parallel / variables 动作；模板与 trace；可视化编辑器；运行历史与失败重试
- **H3 可观测性**：实体统计、Logbook、历史保留、通知中心持久化、审计日志查询
- **H4 仪表盘**：区域实体卡片、快捷场景、自动化摘要、布局持久化、拖拽排序、移动端布局
- **H5 安全与运维**：admin / member / guest 权限矩阵、长期 API Token、登录限流与锁定、配置备份/恢复与快照、健康检查指标
- **H6 Assist**：11 个 HA 意图、多轮对话 API、实体别名与消歧、浏览器 Web Speech 语音页、危险操作确认与白名单
- **H7.1 HA 状态契约**：`GET /api/states`、WebSocket `get_states` / `subscribe_events` / `state_changed`
- **H7.2 HA 服务注册表**：`GET /api/services`、`POST /api/services/{domain}/{service}`，entity/device/area 目标与逐实体执行结果
- **H7.3 HA 注册表视图**：`/api/config/areas|devices|entities`、区域/平台筛选与实体 `entity_category`
- **H7.4 HA 共享卡片**：`EntityCard`/`EntityRow`/`AreaCard`、状态色与密度 tokens、Dashboard 与实体列表接入
- **H7.5 MoreInfo 弹窗**：实体状态/属性/历史曲线/快捷动作，遮罩与 ESC 关闭，Dashboard 与实体列表入口
- **H7.6 注册表页面**：`/entities` 区域实体合并页（按区域聚合设备/实体/运行中统计，旧 `/areas` 重定向）、`/devices/:id` 设备详情、实体详情复用共享 MoreInfo
- **简化导航**：主导航保留全景首页、概览、户型编辑、设备中心、语音、实体、智能联动 7 个入口；场景与自动化合并为 `/linkage` 页签页；日志、通知、审计、环境、集成、设置收进右上角「更多」菜单
- **登录全景首页**：登录后默认进入 `/view3d`，顶部实时显示当前日期、时间、天气状态与湿度，3D 全景为主体视图
- **Lens 光感主题**：参考 design-systems 项目的 Lens 体系（MIT），采用基础版雾蓝背景 `#cfdeed`、白色玻璃次级表面与薄荷绿强调色 `#2f9e6a`，登录页、导航、卡片、表格、弹窗和 3D 全景统一提亮
- **Lens 组件抄写**：按 Lens 组件板复刻按钮、圆形图标按钮、拨动开关、选择胶囊/页签、进度条、状态选择块与凹陷选项等并替换现有控件；不实现 WebGL 背景、指针折射、涟漪等额外动态层
- **概览能源仪表盘**：顶部 6 项紧凑指标，水表/电表/WiFi/温度/湿度 5 张图表卡（柱状、面积、折线、环形仪表、舒适区间），能源分布流向图，房间环境与设备功率实时表；接入模拟水表/电表/WiFi 计量与真实环境/设备数据
- **2D 编辑器优化**：移除 3D 视图切换与编辑器 `Canvas3D`；家具方块不显示英文缩写，改为放大中文名称，微小设备以单字中文提示
- **H7.7 Service Call 对话框**：服务/目标选择、selector 字段生成、pending/success/error、卡片与详情页入口
- **H7.8 仪表盘编辑与命令面板**：实体卡片显隐/排序持久化、`Ctrl/Cmd+K` 页面与实体搜索跳转
- **H8.1 3D 全景展示**：`/view3d` 透视相机从户型中心正上方垂直俯视、仅一个固定视角、实心墙体、按闭合墙体空间生成地板注解（客餐厅石木/卧室木/厨卫石材）、房间区块悬停名称与地板类型、点击房间筛选设备并控制；隐藏灯具模型，用房间明暗表达开灯状态，布局只读且不触发户型保存
- **H8.2 现代主题与性能**：灰白黑设计变量、家具建模细节、点击处快捷菜单、路由懒加载与页面过渡动画
- **H8.3 用户调整演示户型**：不规则 168㎡，设备平台、次卧1、餐厅、厨房、双卫、主卧、客厅、玄关、次卧2 和阳台；11 个区域、131 个图元、88 件家具、38 台设备
- **H8.4 全景性能**：房间地板按材质合并、房间命中区域按房间合并、墙体合并、全景关闭后处理；Benchmark 从约 44 FPS 提升到 60 FPS，Draw Call 1039 → 671，结果见 `docs/benchmark-view3d.md`

## 自动化测试

| 范围 | 结果 |
|---|---|
| 后端 pytest | **102 passed** |
| 前端单元测试 | **39 passed** |
| 新功能 Playwright E2E | **36 passed** |
| 前端 lint | 0 error（3 个既有 hook warning） |
| 前端 build | 通过 |

门禁 E2E 覆盖：

- 可视化自动化编辑器（3）
- 通知中心（1）
- 审计日志（1）
- Dashboard 布局与拖拽（2）
- 移动端布局（1）
- 角色访问（3）
- 配置备份（1）
- NL 危险操作确认与白名单（2）
- 语音助手（3）
- 3D 渲染冒烟（1）
- 2.5D 全景只读视图（1）

`scripts/auto_advance.ps1` 在每轮 CLI 推进前后都会执行上述后端、前端与 E2E 门禁。

## 第 13 周检查二复验（2026-12-15）

- 后端 102 passed；前端单元 39 passed；门禁 E2E 36 passed；前端 lint 0 error；build 通过。
- 演示主线“建图 → 布家具 → 控制 → 看状态”已跑通；3D 全景 60 FPS、Draw Call 671。
- 汇报文档：`docs/week13/智能家居系统第13周检查二汇报.docx`（PDF 与 Markdown 同目录）。
- 交付标签：`week13-iteration2`。

## 运行状态

`docker compose ps`：

- `smart-home-db`：healthy
- `smart-home-mqtt`：healthy（1883 + 8883 TLS）
- `smart-home-backend`：up
- `smart-home-frontend`：up

`GET /api/health`：

- `status=ok`
- `reasons=[]`
- 数据库延迟约 2 ms
- WS 客户端、MQTT、自动化指标正常

## 演示入口

- 前端：http://localhost:8080
- 概览：http://localhost:8080/dashboard
- 设备中心：http://localhost:8080/devices
- 实体：http://localhost:8080/entities
- 自动化：http://localhost:8080/automations
- 语音助手：http://localhost:8080/assist
- 日志：http://localhost:8080/logbook
- 通知：http://localhost:8080/notifications
- 审计：http://localhost:8080/audit
- 设置 / 备份：http://localhost:8080/settings
- 接口文档：http://localhost:8000/docs

默认账号：`admin / admin123`。

## 本轮端到端实测

- Assist 文本指令「打开主卧灯」→ 创建对话、返回回复与 `hassIntent`
- 「打开主灯」→ 返回多房间候选，不静默执行
- 「打开客厅主灯」→ 别名最长匹配并执行
- 「打开电视柜插座」→ 返回危险确认面板与 HMAC 令牌；确认后执行；篡改令牌返回 `422`
- `/assist` 页面可语音识别、文字回退、TTS 播报开关
- 登录连续失败 5 次 → `429` 且带 `Retry-After`
- API Token 创建后可调用接口，撤销后失效
- 配置导出、快照创建/删除正常
- Dashboard 布局保存后刷新仍生效，拖拽排序可用
- 通知中心未读角标与全部已读正常
- 审计日志可按动作筛选并展开详情

## 3D 渲染升级（2026-12-07）

- 光照：暖色黄昏主光 + 冷色补光 + 半球光 + 室内暖色点光；AgX tone mapping，PCF 阴影 + ContactShadows。
- 环境：drei `Environment` + `Lightformer` 运行时烘 PMREM，不依赖 HDR 文件或外网。
- 材质：Canvas 运行时生成木地板、木纹、织物、石材、石膏、地毯贴图，模块级缓存；家具按 fabric / wood / stone / metal / ceramic / painted 预设套用，并对用户选色做低饱和处理。
- 后处理：`@react-three/postprocessing` 组合 N8AO、Bloom、Vignette；新增依赖 `@react-three/postprocessing`、`postprocessing`，并将 `@react-three/fiber` 升至 9.8.2。
- 交互：墙体默认实体，底栏可切换透视；2D/3D 切换、拖拽、选中均保持正常。
- 门禁新增 `tests/render-3d.spec.ts`：WebGL2 上下文、画布尺寸、帧截图非空、2D 回切与控制台无错误。

### 3D 性能档位（2026-12-08）

- 底栏新增「画质 高 / 中 / 低」，默认中；右上角 HUD 实时显示 FPS。
- 高：dpr 1.6、2048 阴影、N8AO high、Bloom 6 级、MSAA 4。
- 中：dpr 1.15、1024 阴影、N8AO medium、Bloom 4 级、MSAA 2。
- 低：dpr 1、关闭后处理与设备点光源，仅保留 IBL/PBR 与基础阴影。
- 阴影贴图改为静态更新：只有家具/墙体变化或画质切换时才重新烘焙，避免每帧重画整场景阴影。
- 实测环境：RTX 5060 Ti、Chromium headed、画布 1000×944、DPR 1、240Hz 上限：
  - 高：**173 FPS**
  - 中：**235 FPS**
  - 低：**239 FPS**
- 若实际浏览器只有 10–20 FPS：
  - 先看右上角 HUD；窗口被遮挡/最小化时浏览器会主动降帧，聚焦窗口后恢复。
  - 在 `chrome://gpu` 确认硬件加速已开启；必要时关闭其他占用 GPU 的标签页或远程桌面。
  - 切换到「画质 低」可绕过 N8AO/Bloom/MSAA，优先保证流畅。

## 已知限制

- 原 Home3D 户型编辑器的 12 个历史 Playwright 用例仍为既有失败，未纳入本轮门禁；新功能与 F1–F5 主路径不受影响。
- 浏览器 Web Speech 依赖浏览器实现，Chrome/Edge 支持较好；不支持时自动回退到文字输入。
- 语音识别在非安全上下文（非 localhost / 非 HTTPS）可能被浏览器禁用。
- 登录限流状态保存在进程内存，多 worker 各自计数；审计记录持久化。
- 自动快照按天运行，保留份数由 `BACKUP_SNAPSHOT_RETENTION` 控制。


