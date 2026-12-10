# 上游来源说明（Home3D）

- 项目：Home3D — Open-Source 3D Home Designer
- 仓库：https://github.com/lohith9/Home_View
- 锁定 commit：`392bb92cbb5cf13a673795193aadb5e9c62b5bfe`
- 获取方式：`codeload.github.com` 下载该 commit 的 zip，取 `frontend/` 目录
- 上游文档备份：`docs/upstream/Home3D-README.md`、`docs/upstream/Home3D-ARCHITECTURE.md`

## 许可证状态

上游仓库的 GitHub `license` 字段为空，仓库中未发现 LICENSE 文件。本项目仅将其用于课程设计学习，并在 README、文档与答辩中明确标注来源；不主张上游引擎/编辑器的原创性。若需商用或再分发，应先联系上游作者确认授权。

## 我们做了什么（相对上游）

### 保留
- `src/engine/`（约束、碰撞、依赖引擎）与 2D/3D 画布核心交互
- 撤销/重做、网格吸附、门窗贴墙、参数化依赖
- 原有 Playwright 测试与构建配置

### 新增/改造
1. **服务端持久化适配器**：`src/hooks/useFloorplanPersistence.js`
   - 启动加载 `GET /api/floorplan`
   - 设计 store 变更防抖 `PUT /api/floorplan`（revision 乐观锁，409 自动重载）
   - localStorage 仅保留为导入/导出与本地备份
2. **动态类型库**：`Sidebar` 从 `GET /api/furniture-types` 读取，新增类型无需改前端
3. **设备状态层**：`useDeviceStore` + WebSocket；2D 徽标 `DeviceBadge2D`、3D 效果 `DeviceEffect3D`
4. **设备绑定**：后端按图元 `objectId` 自动创建/删除设备投影，平面图 JSON 保持 Home3D 原生结构
5. **应用壳**：React Router + 登录 + 设备中心 / 场景 / 环境 / 设置页面
6. **房间维度**：图元增加 `roomId`（上游无房间概念），属性面板可切换
7. **离线可靠性**：移除 drei `Environment` 的 CDN HDR 依赖，避免答辩断网白屏
8. **窄屏适配**：小窗口下隐藏属性面板、压缩侧边栏，保证画布可用
9. **3D 模型注册表**：`FurnitureModels3D.jsx` 为沙发、床、衣柜、电视、书桌、书架、橱柜、冰箱、灶台、水槽、卫浴、绿植、空调、吊灯、窗帘、除湿机、加湿器、插座、传感器提供独立模型；未知类型回退通用模型
10. **3D 实时状态与透视墙体**：灯光点光源、空调出风面板、窗帘开合、设备状态灯；默认实体墙体，可在底栏切换为半透明查看室内
11. **演示数据升级**：16m×11m（176㎡）四室两厅两卫户型、14 个区域、88 件家具、126 个图元、34 台设备、5 个场景（回家/离家/睡眠/观影/晨起）、4 条自动规则
12. **实体层**：Area → Device → Entity 三级模型，实体状态/属性/历史，实体详情页与服务调用
13. **MQTT 接入**：Mosquitto 容器、retained 状态、`/set` 命令主题、外部 MQTT 客户端可控制实体
14. **HA MQTT Discovery**：为全部实体发布 `homeassistant/.../config`，真实 HA 可自动发现
15. **自动化引擎**：Trigger / Condition / Action + `automation_runs.trace`，支持手动运行与自动触发
16. **持续路线图**：`docs/ROADMAP.md` 记录 HA 级任务拆分与完成状态
17. **MQTT 认证/ACL**：Mosquitto 启动时生成密码文件与 ACL，默认禁止匿名
18. **历史保留**：`HISTORY_RETENTION_DAYS` + 定时清理任务
19. **自动化高级动作**：choose / repeat / notification / scene
20. **概览 Dashboard**：区域实体卡片、快捷场景、自动化摘要
21. **MQTT 触发器 / parallel / notification toast**：自动化能力继续向 HA 靠拢
22. **MQTT TLS 8883**：一次性 certgen 容器生成 CA/服务端证书，后端默认 TLS 连接
23. **环境渲染升级**：暖色黄昏 IBL、AgX tone mapping、程序化 PBR 贴图、N8AO/Bloom/Vignette 后处理，墙体默认实体

### 单位约定
- Home3D 对象坐标单位为 **厘米**；`Canvas3D` 内 `SCALE = 100` 换算为米。
- 后端 `floorplans.data` 原样存厘米，不做二次换算。
