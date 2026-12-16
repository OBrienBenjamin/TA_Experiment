# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for Windows, macOS and Linux.   Build from the repo root:
#     pyinstaller --noconfirm --clean installer/TA_Experiment.spec
# Output: dist/TA_Experiment/ (all systems) and dist/TA_Experiment.app (macOS).
import os
import sys
from PyInstaller.utils.hooks import collect_all

HERE = os.path.abspath(SPECPATH)          # the installer/ folder
ROOT = os.path.dirname(HERE)              # the repo root

datas, binaries, hiddenimports = [], [], []
for pkg in ("imageio_ffmpeg",):           # bundles the ffmpeg binary
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

if sys.platform == "win32":
    ICON = os.path.join(HERE, "icon.ico")
elif sys.platform == "darwin":
    ICON = os.path.join(HERE, "icon.icns")
else:
    ICON = None
if ICON and not os.path.isfile(ICON):
    ICON = None

a = Analysis(
    [os.path.join(ROOT, "app.py")],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="TA_Experiment",
    debug=False,
    strip=False,
    upx=False,
    console=False,                         # windowed: no terminal window
    icon=ICON,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="TA_Experiment",
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="TA_Experiment.app",
        icon=ICON,
        bundle_identifier="com.obrienbenjamin.ta-experiment",
        info_plist={
            "CFBundleName": "TA_Experiment",
            "CFBundleDisplayName": "TA Experiment",
            "NSHighResolutionCapable": True,
        },
    )
