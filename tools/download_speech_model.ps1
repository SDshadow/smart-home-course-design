<#
.SYNOPSIS
  Download the offline Vosk Chinese speech model used by /api/speech/transcribe.

.DESCRIPTION
  Downloads vosk-model-small-cn-0.22.zip (~44 MB) and extracts it to
  backend/models/vosk-model-small-cn-0.22. Tries the Hugging Face mirror first
  (fast in mainland China), then the official alphacephei.com host.

  The model is not committed to git (backend/models/ is ignored); run this
  script once after cloning, or use the hint shown in the voice assistant page
  when the model is missing.
#>
param(
  [string]$Target = (Join-Path $PSScriptRoot '..\backend\models')
)

$ErrorActionPreference = 'Stop'
$Target = [IO.Path]::GetFullPath($Target)
New-Item -ItemType Directory -Force -Path $Target | Out-Null

$zip = Join-Path $Target 'vosk-model-small-cn-0.22.zip'
$dir = Join-Path $Target 'vosk-model-small-cn-0.22'
if (Test-Path (Join-Path $dir 'am\final.mdl')) {
  Write-Host "Speech model already present: $dir"
  exit 0
}

$urls = @(
  'https://hf-mirror.com/localstack/vosk-models/resolve/main/vosk-model-small-cn-0.22.zip',
  'https://alphacephei.com/vosk/models/vosk-model-small-cn-0.22.zip'
)

foreach ($url in $urls) {
  try {
    Write-Host "Downloading speech model: $url"
    if (Test-Path $zip) { Remove-Item $zip -Force }
    $curl = Get-Command curl.exe -ErrorAction SilentlyContinue
    if ($curl) {
      & curl.exe -L --fail --retry 3 --retry-delay 2 -o $zip $url
      if ($LASTEXITCODE -ne 0) { throw "curl exit $LASTEXITCODE" }
    } else {
      Invoke-WebRequest -Uri $url -OutFile $zip
    }
    $size = (Get-Item $zip).Length
    if ($size -lt 40000000) { throw "Incomplete download ($size bytes)" }
    Write-Host ("Downloaded {0:N1} MB" -f ($size / 1MB))
    Expand-Archive -Path $zip -DestinationPath $Target -Force
    if (Test-Path (Join-Path $dir 'am\final.mdl')) {
      Write-Host "Speech model ready: $dir"
      exit 0
    }
    throw 'Model files not found after extraction'
  } catch {
    Write-Warning ("Download failed from {0}: {1}" -f $url, $_.Exception.Message)
  }
}

Write-Error 'All download sources failed. Download vosk-model-small-cn-0.22.zip manually and extract it to backend/models/'
exit 1
