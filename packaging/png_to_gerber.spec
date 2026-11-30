# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for Windows and Linux release builds.

From the repository root, after `pip install -e ".[build]"`:

    python -m PyInstaller --noconfirm --clean packaging/png_to_gerber.spec

The executable is written to dist/png-to-gerber/.
"""

import sys
import tomllib
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(SPECPATH).resolve().parent
ICON = ROOT / "src" / "png_to_gerber" / "gui" / "assets" / "icon.ico"
ICON_PNG = ROOT / "src" / "png_to_gerber" / "gui" / "assets" / "icon.png"


def _version_tuple(version: str) -> tuple[int, int, int, int]:
    parts = []
    for piece in version.split("."):
        digits = ""
        for char in piece:
            if not char.isdigit():
                break
            digits += char
        parts.append(int(digits) if digits else 0)
    while len(parts) < 4:
        parts.append(0)
    return tuple(parts[:4])


def _windows_version_file() -> str | None:
    """Windows file properties, kept in step with pyproject.toml."""
    if sys.platform != "win32":
        return None
    with (ROOT / "pyproject.toml").open("rb") as handle:
        version = tomllib.load(handle)["project"]["version"]
    file_version = _version_tuple(version)
    text = f"""VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={file_version},
    prodvers={file_version},
    mask=0x3F,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable(
        '040904B0',
        [
          StringStruct('CompanyName', 'PNG to Gerber'),
          StringStruct('FileDescription', 'PNG to Gerber - PCB Art'),
          StringStruct('FileVersion', '{version}'),
          StringStruct('InternalName', 'png-to-gerber'),
          StringStruct('OriginalFilename', 'png-to-gerber.exe'),
          StringStruct('ProductName', 'PNG to Gerber'),
          StringStruct('ProductVersion', '{version}'),
        ]
      )
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""
    path = ROOT / "build" / "file_version_info.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return str(path)


datas = [(str(ICON_PNG), "png_to_gerber/gui/assets")]
hiddenimports = collect_submodules("png_to_gerber")

# PyInstaller's PySide6, NumPy, OpenCV, Shapely, and Pillow hooks collect the
# libraries those imports actually need. Pulling all of PySide6 would also
# ship unused Qt modules (charts, 3D, bluetooth) and roughly triple the download.

a = Analysis(
    ["entry.py"],
    pathex=[str(ROOT / "src")],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "pytest", "PyQt5", "PyQt6"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="png-to-gerber",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    icon=str(ICON) if sys.platform == "win32" else None,
    version=_windows_version_file(),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name="png-to-gerber",
)
