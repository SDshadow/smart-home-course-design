param(
  [int]$MaxRounds = 5,
  [string]$Model = "opencode-go/deepseek-v4.1-flash",
  [string]$StopFile = "STOP_AUTO",
  [switch]$DryRun,
  [switch]$SkipTests,
  [switch]$SkipE2E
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
  throw "opencode-cli.exe not found. Install OpenCode CLI first."
}

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$cli = Resolve-OpenCodeCli
$logDir = Join-Path $root "logs"
New-Item -ItemType Directory -Force $logDir | Out-Null
$stopPath = Join-Path $root $StopFile

function Invoke-TestGate([string]$phase) {
  if ($SkipTests) { return $true }

  Write-Host "[$phase] backend pytest..." -ForegroundColor Cyan
  & "$root\backend\.venv\Scripts\python.exe" -m pytest "$root\backend" -q 2>&1 | Out-Host
  if ($LASTEXITCODE -ne 0) {
    Write-Host "[$phase] backend tests failed." -ForegroundColor Red
    return $false
  }

  Write-Host "[$phase] frontend lint..." -ForegroundColor Cyan
  Push-Location "$root\frontend"
  try {
    & npm.cmd run lint 2>&1 | Out-Host
    if ($LASTEXITCODE -ne 0) {
      Write-Host "[$phase] frontend lint failed." -ForegroundColor Red
      return $false
    }

    Write-Host "[$phase] frontend unit tests..." -ForegroundColor Cyan
    & npm.cmd run test:unit 2>&1 | Out-Host
    if ($LASTEXITCODE -ne 0) {
      Write-Host "[$phase] frontend unit tests failed." -ForegroundColor Red
      return $false
    }

    Write-Host "[$phase] frontend build..." -ForegroundColor Cyan
    & npm.cmd run build 2>&1 | Out-Host
    if ($LASTEXITCODE -ne 0) {
      Write-Host "[$phase] frontend build failed." -ForegroundColor Red
      return $false
    }

    if (-not $SkipE2E) {
      Write-Host "[$phase] frontend E2E (new feature specs)..." -ForegroundColor Cyan
      & npx.cmd playwright test tests/automation-editor.spec.ts tests/linkage-scenes.spec.ts tests/notification-center.spec.ts tests/audit.spec.ts tests/dashboard-layout.spec.ts tests/mobile-layout.spec.ts tests/role-access.spec.ts tests/settings-backup.spec.ts tests/nl-safety.spec.ts tests/render-3d.spec.ts tests/view3d.spec.ts --reporter=line 2>&1 | Out-Host
      if ($LASTEXITCODE -ne 0) {
        Write-Host "[$phase] frontend E2E failed." -ForegroundColor Red
        return $false
      }
    }
  }
  finally {
    Pop-Location
  }

  return $true
}

Write-Host "CLI: $cli" -ForegroundColor Cyan
Write-Host "Repo: $root" -ForegroundColor Cyan
Write-Host "Stop: create $StopFile in the repo root" -ForegroundColor Yellow

$continueSession = $false

for ($round = 1; $round -le $MaxRounds; $round++) {
  if (Test-Path $stopPath) {
    Write-Host "Detected $StopFile, stopping." -ForegroundColor Yellow
    break
  }

  $branch = git rev-parse --abbrev-ref HEAD 2>$null
  if ($branch -ne "main") {
    Write-Host "Not on main ($branch), stopping." -ForegroundColor Red
    break
  }

  $dirty = git status --porcelain
  if ($dirty) {
    Write-Host "Working tree is dirty, stopping. Commit or revert first." -ForegroundColor Red
    $dirty | Select-Object -First 10
    break
  }

  if (-not (Invoke-TestGate "pre-round $round")) { break }

  $prompt = @"
Read docs/ROADMAP.md and pick the first task marked [ ] or [~]. Complete one minimal deliverable:
1. implement the code;
2. add/update tests and run them;
3. update related docs;
4. git commit and git push.
Only finish one task. Do not start a second one. End with SUMMARY: task id, files changed, test results, commit hash.
For frontend work, verify the actual UI flow in a browser or with a Playwright test that mocks the real API response shape. Do not modify the F1-F5 demo paths. Do not force push.
"@

  $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
  $logPath = Join-Path $logDir "auto-$stamp.jsonl"
  $args = @("run", "--auto", "--format", "json", "--model", $Model)
  if ($continueSession) { $args += "--continue" }
  $args += $prompt

  Write-Host "Round ${round}: invoking OpenCode CLI..." -ForegroundColor Cyan
  if ($DryRun) {
    Write-Host ($cli + " " + ($args -join " ")) -ForegroundColor DarkGray
    break
  }

  & $cli @args 2>&1 | Tee-Object -FilePath $logPath
  $exit = $LASTEXITCODE
  if ($exit -ne 0) {
    Write-Host "CLI exited with $exit, stopping. Log: $logPath" -ForegroundColor Red
    break
  }

  if (-not (Invoke-TestGate "post-round $round")) {
    Write-Host "Post-round gate failed. Fix before continuing." -ForegroundColor Red
    break
  }

  $continueSession = $true
  Write-Host "Round $round done. Log: $logPath" -ForegroundColor Green
}

Write-Host "auto_advance finished." -ForegroundColor Cyan


