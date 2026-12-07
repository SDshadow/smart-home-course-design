param(
  [switch]$Local
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

function Test-Docker {
  try {
    docker info *> $null
    return $LASTEXITCODE -eq 0
  } catch {
    return $false
  }
}

if (-not $Local -and (Test-Docker)) {
  Write-Host "使用 Docker Compose 启动 PostgreSQL + 后端 + 前端..." -ForegroundColor Cyan
  docker compose up -d --build
  Write-Host ""
  Write-Host "前端: http://localhost:8080" -ForegroundColor Green
  Write-Host "接口文档: http://localhost:8000/docs" -ForegroundColor Green
  Write-Host "演示账号: admin / admin123" -ForegroundColor Yellow
  exit 0
}

Write-Host "Docker 未运行，切换到本机开发模式（SQLite + Vite）。" -ForegroundColor Yellow
Write-Host "如需 PostgreSQL，请先启动 Docker Desktop 后执行 .\start.ps1" -ForegroundColor DarkGray

if (-not (Test-Path "$root\backend\.venv")) {
  Write-Host "创建 Python 虚拟环境..." -ForegroundColor Cyan
  python -m venv "$root\backend\.venv"
  & "$root\backend\.venv\Scripts\python.exe" -m pip install --upgrade pip -q
  & "$root\backend\.venv\Scripts\python.exe" -m pip install -r "$root\backend\requirements.txt" -q
}

if (-not (Test-Path "$root\frontend\node_modules")) {
  Write-Host "安装前端依赖..." -ForegroundColor Cyan
  Push-Location "$root\frontend"
  npm install --no-audit --no-fund
  Pop-Location
}

Write-Host "启动后端 http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Start-Process -FilePath "$root\backend\.venv\Scripts\python.exe" `
  -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000", "--reload" `
  -WorkingDirectory "$root\backend"

Write-Host "启动前端 http://127.0.0.1:5173 ..." -ForegroundColor Cyan
Start-Process -FilePath "npm.cmd" -ArgumentList "run", "dev" -WorkingDirectory "$root\frontend"

Write-Host ""
Write-Host "前端: http://localhost:5173" -ForegroundColor Green
Write-Host "接口文档: http://localhost:8000/docs" -ForegroundColor Green
Write-Host "演示账号: admin / admin123" -ForegroundColor Yellow
