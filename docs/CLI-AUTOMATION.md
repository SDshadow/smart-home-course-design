# CLI 自动化推进说明

本机当前有两套可用的 Agent CLI：

## 1. OpenCode CLI（推荐）

- 版本：`2.3.2`
- 路径：`C:\Users\Shadow\AppData\Roaming\ai.opencode.desktop\cli\2.3.2-x64\opencode-cli.exe`
- 服务：后台服务运行在 `http://127.0.0.1:28894`
- 实测：`run` 非交互执行成功，输出 JSONL 事件流并正常退出

### 常用命令

```powershell
$cli = "C:\Users\Shadow\AppData\Roaming\ai.opencode.desktop\cli\2.3.2-x64\opencode-cli.exe"

# 单次任务
& $cli run --auto --format json `
  --model opencode-go/deepseek-v4.1-flash `
  "读取 docs/ROADMAP.md，完成下一个任务并提交推送。"

# 继续当前项目上一次会话
& $cli run --auto --continue --format json "继续下一个任务"

# 指定会话
& $cli run --auto --session ses_xxx --format json "继续"
```

关键参数：

| 参数 | 作用 |
|---|---|
| `--auto` | 自动批准未被显式拒绝的权限 |
| `--format json` | 输出 JSONL 事件流，适合日志 |
| `--model provider/model` | 指定模型 |
| `--continue` | 继续当前目录上一次会话 |
| `--session <id>` | 继续指定会话 |
| `--worktree [name]` | 在独立 git worktree 中运行 |
| `--archived` | 创建归档会话，不出现在会话列表 |

可用模型包含：

```text
opencode-go/deepseek-v4.1-flash
opencode-go/deepseek-v4-pro
opencode-go/claude-haiku-5-5
opencode-go/gemini-4-argon
opencode-go/glm-5.4
...
```

## 2. Claude Code CLI（当前不可用）

- 版本：`2.1.129`
- 路径：`C:\Users\Shadow\AppData\Local\Microsoft\WinGet\Packages\Anthropic.ClaudeCode_...\claude.exe`
- 非交互命令：

```powershell
claude -p "prompt" --permission-mode plan --output-format json --max-budget-usd 0.05
```

- 实测结果：`403 Insufficient account balance`，当前账号无余额，不能用于自动推进。
- 已登录状态：`loggedIn: true`，`authMethod: oauth_token`。

## 3. 无人值守脚本

`scripts/auto_advance.ps1` 使用 OpenCode CLI 循环推进：

```powershell
# 试运行：只打印命令
.\scripts\auto_advance.ps1 -DryRun -MaxRounds 1

# 正式运行：最多 5 轮，每轮一个 roadmap 任务
.\scripts\auto_advance.ps1 -MaxRounds 5

# 停止：在仓库根目录创建 STOP_AUTO 文件
New-Item STOP_AUTO
```

安全门禁：

- 只允许在 `main` 分支运行
- 工作区不干净立即停止
- 每轮开始前跑：
  - 后端 `pytest`
  - 前端 `lint`、`test:unit`、`build`
  - 新增功能 E2E：`automation-editor` / `notification-center` / `audit` / `dashboard-layout` / `mobile-layout` / `role-access` / `settings-backup` / `nl-safety` / `assist-voice` / `render-3d` / `view3d`（共 19 个用例）
- 首次运行 E2E 前需要安装浏览器：`cd frontend; npx playwright install chromium`
- 每轮结束后再跑一遍同样的门禁，防止子会话把回归留在最后一轮
- 每轮只做一个任务
- CLI 退出码非 0 立即停止
- 最多 N 轮，防止无限循环
- 停止文件 `STOP_AUTO`
- 日志写入 `logs/auto-*.jsonl`

可用参数：

```powershell
.\scripts\auto_advance.ps1 -MaxRounds 5 -SkipE2E   # 跳过 E2E（更快）
.\scripts\auto_advance.ps1 -MaxRounds 1 -SkipTests # 只跑一轮且不做门禁
```

注意：`--auto` 会自动批准权限，只应在可信仓库中使用。


