# 数据库说明

本项目使用 SQLAlchemy 2.0 声明式模型，启动时自动 `create_all` 并写入种子数据，因此不强制维护手写 DDL。

- 模型定义：`backend/app/data/models.py`
- 初始化与种子：`backend/app/data/db.py`、`backend/app/data/seed.py`
- 参考建表脚本：`sql/schema.sql`（由模型生成的 PostgreSQL DDL）
- 本地默认：SQLite（`backend/smart_home.db`）
- 容器环境：PostgreSQL 16（`docker-compose.yml` 的 `db` 服务）

## 核心表

| 表 | 用途 |
|---|---|
| `users` / `homes` / `rooms` | 账号、家庭、房间 |
| `floorplans` | Home3D 文档（JSONB，厘米，revision 乐观锁） |
| `furniture_types` | 类型模板 + 能力元数据 |
| `furniture` | 图元投影（供筛选、搜索、设备绑定） |
| `devices` | 设备实例与当前状态（编辑器聚合视图） |
| `entities` | HA 风格实体（climate/light/cover/sensor…），规范状态 |
| `entity_state_logs` | 实体状态历史（详情页曲线/时间线） |
| `device_state_logs` | 设备能力历史 |
| `automations` / `automation_runs` | HA 风格自动化与执行 trace |
| `commands` | 命令与重试/超时结果 |
| `scenes` / `scene_runs` | 场景定义与执行轨迹 |
| `env_samples` | 环境采样 |
| `automation_rules` / `device_overrides` | 自动规则与手动接管 |
| `automations` | HA 风格自动化（trigger / conditions / actions） |
| `automation_runs` | 自动化执行 trace |
| `app_settings` | 温控/环境热配置 |
| `audit_logs` | 关键操作审计 |

## 查看数据

```bash
# 容器
docker compose exec db psql -U smarthome -d smarthome -c "select id,name,type_key,state from devices;"

# 本地 SQLite
sqlite3 backend/smart_home.db "select id,name,type_key,state from devices;"
```

如需重置演示数据：删除 `backend/smart_home.db` 后重启后端；容器环境执行 `docker compose down -v`。
