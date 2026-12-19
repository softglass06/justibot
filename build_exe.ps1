$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path ".venv\Scripts\pyinstaller.exe")) {
    throw "未找到 PyInstaller，请先执行 .venv\Scripts\python.exe -m pip install pyinstaller"
}
Remove-Item -LiteralPath "build" -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath "dist" -Recurse -Force -ErrorAction SilentlyContinue
& ".venv\Scripts\pyinstaller.exe" --noconfirm "justibot.spec"
Write-Host "已生成 dist\JustiBot\JustiBot.exe"
