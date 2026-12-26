"""Skrivbordsversionen av Anno Mod Manager (pywebview + WebView2).

Startar ett eget fönster med gränssnittet i frontend/ och kopplar ihop det med
Api-objektet. Anropas i utvecklingsmiljön med:

    .venv\\Scripts\\python.exe -m anno_mod_manager.gui

I den paketerade exe-filen är det här huvudprogrammet (se packaging/).
"""

from __future__ import annotations

import argparse
import ctypes
import json
import logging
import os
import sys
import threading
import time
from pathlib import Path

from . import __version__
from .paths import AnnoPaths, discover

MUTEX_NAME = "AnnoModManagerMutex"
APP_TITLE = "Anno Mod Manager"

# Håller mutex-handtaget vid liv så länge processen kör.
_mutex_handle: int | None = None
# Resultatet av --smoke-test (skrivs även till fil med --smoke-report).
_smoke_result: dict = {}


def _setup_logging(paths: AnnoPaths) -> None:
    try:
        log_dir = paths.data_dir / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(
            filename=str(log_dir / "app.log"),
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(message)s",
            encoding="utf-8",
        )
        logging.info("Anno Mod Manager %s startar (frozen=%s)", __version__, bool(getattr(sys, "frozen", False)))
    except OSError:
        pass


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


def icon_path() -> Path | None:
    """Fönsterikonen. På Windows kräver pywebview/WinForms en .ico-fil (inte .png)."""
    candidates: list[Path] = []
    if os.name == "nt":
        candidates += [resource_dir() / "assets" / "icon.ico", resource_dir() / "packaging" / "icon.ico"]
    else:
        candidates += [frontend_dir() / "icon.png", resource_dir() / "packaging" / "icon.png"]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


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
    parser.add_argument("--smoke-test", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--smoke-report", metavar="FIL", help=argparse.SUPPRESS)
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
    _setup_logging(paths)
    api = Api(paths)
    index = frontend_dir() / "index.html"
    if not index.is_file():
        _message_box(f"Gränssnittet saknas: {index}", error=True)
        return 2

    window = webview.create_window(
        title=APP_TITLE,
        url=index.as_uri(),
        js_api=api,
        width=1360,
        height=880,
        min_size=(1060, 700),
        background_color="#130e0a",
        text_select=False,
        zoomable=False,
        hidden=bool(args.smoke_test),
    )
    storage = paths.data_dir / "webview"
    storage.mkdir(parents=True, exist_ok=True)

    icon = icon_path()
    start_kwargs: dict = {"debug": args.debug, "private_mode": False, "storage_path": str(storage)}
    if icon is not None:
        start_kwargs["icon"] = str(icon)

    if args.smoke_test:
        # Röktest för den paketerade exe-filen: öppnar fönstret dolt, väntar på att
        # paketlistan renderats och avslutar sedan med kod 0 (eller 1 vid fel).
        # Samma start-argument som vanligt läge, så att även ikonen testas.
        _start_smoke_probe(window, args.smoke_report)
        try:
            webview.start(**start_kwargs)
        except Exception as exc:  # noqa: BLE001
            logging.exception("Röktestet kunde inte starta fönstret")
            _smoke_result.update(ok=False, error=f"{type(exc).__name__}: {exc}")
            if args.smoke_report:
                try:
                    Path(args.smoke_report).write_text(json.dumps(_smoke_result, ensure_ascii=False), encoding="utf-8")
                except OSError:
                    pass
            return 1
        return 0 if _smoke_result.get("ok") else 1

    try:
        webview.start(**start_kwargs)
    except Exception as exc:  # noqa: BLE001 – hellre ett tydligt fel än ett tyst försvinnande
        logging.exception("Fönstret kunde inte startas")
        _message_box(
            "Anno Mod Manager kunde inte starta fönstret.\n"
            f"{type(exc).__name__}: {exc}\n\n"
            f"Detaljer finns i loggen: {paths.data_dir / 'logs' / 'app.log'}",
            error=True,
        )
        return 1
    return 0


def _start_smoke_probe(window, report_path: str | None) -> None:
    def probe() -> None:
        result: dict = {"ok": False, "packages": 0, "error": ""}
        try:
            for _ in range(90):
                time.sleep(0.5)
                count = window.evaluate_js("document.querySelectorAll('.pkg').length")
                if count:
                    result.update(
                        ok=True,
                        packages=int(count),
                        profile=window.evaluate_js("document.getElementById('profile-select').value"),
                        title=window.evaluate_js("document.title"),
                        version=window.evaluate_js("(document.querySelector('.about-version') || {}).textContent || ''"),
                    )
                    break
            else:
                result["error"] = "timeout: paketlistan renderades inte"
        except Exception as exc:  # noqa: BLE001
            result["error"] = f"{type(exc).__name__}: {exc}"
        _smoke_result.update(result)
        logging.info("Röktest: %s", json.dumps(result, ensure_ascii=False))
        if report_path:
            try:
                Path(report_path).write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
            except OSError:
                pass
        try:
            window.destroy()
        except Exception:  # noqa: BLE001
            pass

    threading.Thread(target=probe, daemon=True).start()


if __name__ == "__main__":
    raise SystemExit(main())
