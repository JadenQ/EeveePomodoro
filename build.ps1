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
Compress-Archive -Path $exe, "$root\README.md" -DestinationPath $zip

Write-Host "OK: $exe"
Write-Host "OK: $zip"
