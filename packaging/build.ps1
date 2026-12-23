$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
$python = '.venv/Scripts/python.exe'
$chrome = Join-Path $env:LOCALAPPDATA 'ms-playwright/chromium-1234/chrome-win64'
if (!(Test-Path "$chrome/chrome.exe")) { throw 'Missing tested Chromium build 1234' }
& $python -m PyInstaller -y --windowed --onedir --noupx --distpath dist/0.3.1 --name '闲鱼宝' --paths . --specpath build --copy-metadata langgraph --copy-metadata langchain-core --collect-data playwright packaging/desktop.py
if ($LASTEXITCODE) { throw 'PyInstaller failed' }
$target = 'dist/0.3.1/闲鱼宝/_internal/chromium'
New-Item $target -ItemType Directory -Force | Out-Null
Copy-Item "$chrome/*" $target -Recurse -Force
