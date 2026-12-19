# JustiBot Windows local package. Build with .venv\Scripts\pyinstaller.exe justibot.spec
from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules

root = Path(SPECPATH)
hiddenimports = collect_submodules("app")

a = Analysis(
    [str(root / "run.py")],
    pathex=[str(root / "backend")],
    binaries=[],
    datas=[(str(root / "frontend"), "frontend")],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name="JustiBot",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
)
