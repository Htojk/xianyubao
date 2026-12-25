$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
$python = '.venv/Scripts/python.exe'
$chrome = Join-Path $env:LOCALAPPDATA 'ms-playwright/chromium-1234/chrome-win64'
if (!(Test-Path "$chrome/chrome.exe")) { throw 'Missing tested Chromium build 1234' }
& $python -m PyInstaller -y --windowed --onedir --noupx --distpath dist/0.13.1 --name '闲鱼宝' --paths . --specpath build --copy-metadata langgraph --copy-metadata langchain-core --collect-data playwright --add-data "../xianyubao/domain/regions.json:xianyubao/domain" packaging/desktop.py
if ($LASTEXITCODE) { throw 'PyInstaller failed' }
$target = 'dist/0.13.1/闲鱼宝/_internal/chromium'
New-Item $target -ItemType Directory -Force | Out-Null
Copy-Item "$chrome/*" $target -Recurse -Force
# Conda Python links _ctypes against Library/bin/ffi.dll.
$prefix = & $python -c "import sys; print(sys.base_prefix)"
foreach ($dll in 'ffi.dll','LIBBZ2.dll','libexpat.dll','libmpdec-4.dll','libssl-3-x64.dll','sqlite3.dll') {
    $lib = Join-Path $prefix "Library/bin/$dll"
    if (Test-Path $lib) { Copy-Item $lib (Split-Path $target) -Force }
}
