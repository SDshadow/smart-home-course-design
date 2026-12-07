param(
  [int]$MaxRounds = 5,
  [string]$Model = "opencode-go/deepseek-v4.1-flash",
  [string]$StopFile = "STOP_AUTO",
  [switch]$DryRun,
  [switch]$SkipTests
)

$ErrorActionPreference = "Stop"

function Resolve-OpenCodeCli {
  $fromPath = (Get-Command opencode-cli -ErrorAction SilentlyContinue).Source
  if ($fromPath) { return $fromPath }

  $root = Join-Path $env:APPDATA "ai.opencode.desktop\cli"
  $found = Get-ChildItem $root -Recurse -Filter "opencode-cli.exe" -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 1
  if ($found) { return $found.FullName }
  throw "未找到 opencode-cli.exe，请确认 OpenCode CLI 已安装。"
}

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$cli = Resolve-OpenCodeCli
$logDir = Join-Path $root "logs"
New-Item -ItemType Directory -Force $logDir | Out-Null
$stopPath = Join-Path $root $StopFile

Write-Host "CLI: $cli" -ForegroundColor Cyan
Write-Host "仓库: $root" -ForegroundColor Cyan
Write-Host "停止方式: 在仓库根目录创建 $StopFile" -ForegroundColor Yellow

$continueSession = $false

for ($round = 1; $round -le $MaxRounds; $round++) {
  if (Test-Path $stopPath) {
    Write-Host "检测到 $StopFile，停止。" -ForegroundColor Yellow
    break
  }

  $branch = git rev-parse --abbrev-ref HEAD 2>$null
  if ($branch -ne "main") {
    Write-Host "当前分支不是 main（$branch），停止。" -ForegroundColor Red
    break
  }

  $dirty = git status --porcelain
  if ($dirty) {
    Write-Host "工作区不干净，停止。请先提交或还原改动。" -ForegroundColor Red
    $dirty | Select-Object -First 10
    break
  }

  if (-not $SkipTests) {
    Write-Host "运行后端测试..." -ForegroundColor Cyan
    & "$root\backend\.venv\Scripts\python.exe" -m pytest "$root\backend" -q
    if ($LASTEXITCODE -ne 0) {
      Write-Host "测试失败，停止。" -ForegroundColor Red
      break
    }
  }

  $prompt = @"
读取 docs/ROADMAP.md，选择第一个标记为 [ ] 或 [~] 的任务，完成一个最小可交付闭环：
1. 实现代码；
2. 增加/更新测试并运行；
3. 更新相关文档；
4. git commit 并 git push。
只完成一个任务，不要开始第二个任务。完成后输出 SUMMARY：任务编号、改动文件、测试结果、commit hash。
不要修改 F1-F5 演示路径，不要 force push。
"@

  $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
  $logPath = Join-Path $logDir "auto-$stamp.jsonl"
  $args = @("run", "--auto", "--format", "json", "--model", $Model)
  if ($continueSession) { $args += "--continue" }
  $args += $prompt

  Write-Host "第 $round 轮：调用 OpenCode CLI..." -ForegroundColor Cyan
  if ($DryRun) {
    Write-Host ($cli + " " + ($args -join " ")) -ForegroundColor DarkGray
    break
  }

  & $cli @args 2>&1 | Tee-Object -FilePath $logPath
  $exit = $LASTEXITCODE
  if ($exit -ne 0) {
    Write-Host "CLI 退出码 $exit，停止。日志：$logPath" -ForegroundColor Red
    break
  }

  $continueSession = $true
  Write-Host "本轮完成，日志：$logPath" -ForegroundColor Green
}

Write-Host "auto_advance 结束。" -ForegroundColor Cyan
