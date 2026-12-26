# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller-spec för Anno Mod Manager (onedir, windowed – inget konsolfönster).

Bygg via packaging/build_release.ps1 (rekommenderas) eller direkt:
    .venv\\Scripts\\python.exe -m PyInstaller --noconfirm --clean packaging\\AnnoModManager.spec
Resultat: dist\\AnnoModManager\\AnnoModManager.exe (+ _internal\\)
"""

from pathlib import Path

from PyInstaller.utils.hooks import collect_all

ROOT = Path(SPECPATH).resolve().parent
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
PARTS = [int(p) for p in VERSION.split(".") if p.isdigit()]
PARTS = (PARTS + [0, 0, 0, 0])[:4]

BUILD_DIR = ROOT / "build"
BUILD_DIR.mkdir(parents=True, exist_ok=True)

# Windows-versionsresursen skapas från mallen (enda versionkällan: VERSION).
_template = (ROOT / "packaging" / "version_info.txt.template").read_text(encoding="utf-8")
VERSION_FILE = BUILD_DIR / "version_info.txt"
VERSION_FILE.write_text(
    _template.replace("{{VERSION}}", VERSION).replace("{{VERSION_TUPLE}}", ", ".join(str(p) for p in PARTS)),
    encoding="utf-8",
)

# pywebview har plattformsmoduler och DLL:er (WebView2) som måste följa med.
webview_datas, webview_binaries, webview_hidden = collect_all("webview")

a = Analysis(
    [str(ROOT / "run_gui.py")],
    pathex=[str(ROOT)],
    binaries=webview_binaries,
    datas=webview_datas
    + [
        (str(ROOT / "frontend"), "frontend"),
        (str(ROOT / "VERSION"), "."),
        (str(ROOT / "packaging" / "icon.ico"), "assets"),
        (str(ROOT / "packaging" / "icon.png"), "assets"),
    ],
    hiddenimports=webview_hidden
    + [
        "webview.platforms.winforms",
        "webview.platforms.edgechromium",
        "webview.platforms.mshtml",
        "clr_loader",
        "pythonnet",
        "anno_mod_manager.api",
        "anno_mod_manager.gui",
        "anno_mod_manager.paths",
        "anno_mod_manager.catalog",
        "anno_mod_manager.profiles",
        "anno_mod_manager.stash",
        "anno_mod_manager.logscan",
        "anno_mod_manager.builtin",
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "matplotlib",
        "scipy",
        "numpy",
        "pandas",
        "IPython",
        "notebook",
        "jupyter",
        "PyQt5",
        "PyQt6",
        "PySide2",
        "PySide6",
        "pytest",
        "PIL",
    ],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="AnnoModManager",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ROOT / "packaging" / "icon.ico"),
    version=str(VERSION_FILE),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="AnnoModManager",
)
