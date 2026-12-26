"""Skrivbordsversionen av Anno Mod Manager (pywebview + WebView2).

Startar ett eget fönster med gränssnittet i frontend/ och kopplar ihop det med
Api-objektet. Anropas i utvecklingsmiljön med:

    .venv\\Scripts\\python.exe -m anno_mod_manager.gui

I den paketerade exe-filen är det här huvudprogrammet (se packaging/).
"""

from __future__ import annotations

import argparse
import ctypes
import os
import sys
from pathlib import Path

from .paths import discover

MUTEX_NAME = "AnnoModManagerMutex"
APP_TITLE = "Anno Mod Manager"

# Håller mutex-handtaget vid liv så länge processen kör.
_mutex_handle: int | None = None


def resource_dir() -> Path:
    """Mappen med frontend/ (bredvid koden i utveckling, i _internal när den är paketerad)."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        candidate = Path(base)
        if (candidate / "frontend").is_dir():
            return candidate
        return candidate
    return Path(__file__).resolve().parent.parent


def frontend_dir() -> Path:
    return resource_dir() / "frontend"


def _message_box(text: str, *, error: bool = False) -> None:
    if os.name == "nt":
        flags = 0x10 if error else 0x40  # MB_ICONERROR / MB_ICONINFORMATION
        try:
            ctypes.windll.user32.MessageBoxW(None, text, APP_TITLE, flags)
            return
        except Exception:  # noqa: BLE001
            pass
    print(text, file=sys.stderr)


def _single_instance() -> bool:
    """True om ingen annan instans av appen redan kör. Håller mutexen tills processen avslutas."""
    global _mutex_handle
    if os.name != "nt":
        return True
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
    _mutex_handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
    ERROR_ALREADY_EXISTS = 183
    return not (_mutex_handle and ctypes.get_last_error() == ERROR_ALREADY_EXISTS)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="anno-mod-gui", description="Anno Mod Manager – skrivbordsapp")
    parser.add_argument("--data-dir", metavar="MAPPE", help="Egen mapp för profiler och state")
    parser.add_argument("--debug", action="store_true", help="Utvecklarläge (utvecklarkonsol)")
    args = parser.parse_args(argv)

    if not _single_instance():
        _message_box("Anno Mod Manager körs redan.")
        return 0

    try:
        import webview
    except ImportError:
        _message_box(
            "pywebview saknas. Kör i utvecklingsmiljön med:\n.venv\\Scripts\\python.exe -m anno_mod_manager.gui",
            error=True,
        )
        return 2

    from .api import Api

    paths = discover(data_dir=Path(args.data_dir) if args.data_dir else None)
    api = Api(paths)
    index = frontend_dir() / "index.html"
    if not index.is_file():
        _message_box(f"Gränssnittet saknas: {index}", error=True)
        return 2

    icon = frontend_dir() / "icon.png"
    webview.create_window(
        title=APP_TITLE,
        url=index.as_uri(),
        js_api=api,
        width=1360,
        height=880,
        min_size=(1060, 700),
        background_color="#130e0a",
        text_select=False,
        zoomable=False,
    )
    storage = paths.data_dir / "webview"
    storage.mkdir(parents=True, exist_ok=True)
    start_kwargs: dict = {"debug": args.debug, "private_mode": False, "storage_path": str(storage)}
    if icon.is_file():
        start_kwargs["icon"] = str(icon)
    webview.start(**start_kwargs)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
