# -*- mode: python ; coding: utf-8 -*-
"""Build reproducible de un único ejecutable con PyInstaller."""

from PyInstaller.utils.hooks import collect_submodules
import sys

# El servidor MCP es opcional y arrastra dependencias grandes (mcp, uvicorn,
# cryptography). El ejecutable del dashboard no lo necesita.
excluded = {"app.mcp_server"}
if sys.platform != "win32":
    # El módulo Win32 importa ctypes.wintypes; no debe analizarse en Linux/macOS.
    excluded.add("app.core.tray_win")
hiddenimports = [name for name in collect_submodules("app") if name not in excluded]

a = Analysis(
    ["launcher.py"],
    pathex=[],
    binaries=[],
    datas=[("app/frontend", "frontend")],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["app.core.tray_win"] if sys.platform != "win32" else [],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="Docket",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
