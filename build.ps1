param(
    [string]$Version = "1.0.0"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

python -m PyInstaller --noconfirm --onefile --windowed `
    --name EeveePomodoro `
    --icon "$root\app_icon.ico" `
    --add-data "$root\app\assets;assets" `
    --distpath "$root\dist" `
    --workpath "$root\build" `
    --specpath "$root\build" `
    "$root\app\main.py"

$exe = Join-Path $root "dist\EeveePomodoro.exe"
if (!(Test-Path $exe)) { throw "build failed: $exe not found" }

$zip = Join-Path $root "dist\EeveePomodoro-$Version-win64.zip"
if (Test-Path $zip) { Remove-Item $zip -Force }
$stage = Join-Path $root "build\package"
if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }
New-Item -ItemType Directory -Path $stage -Force | Out-Null
Copy-Item $exe (Join-Path $stage "EeveePomodoro.exe") -Force
Copy-Item "$root\README.md" (Join-Path $stage "README.md") -Force
Add-Type -AssemblyName System.IO.Compression.FileSystem
[System.IO.Compression.ZipFile]::CreateFromDirectory($stage, $zip)
if ((Get-Item $zip).Length -lt 1MB) { throw "build failed: zip is unexpectedly small" }

Write-Host "OK: $exe"
Write-Host "OK: $zip"
