"""Anno Mod Manager – profilbaserad modhantering för Anno 1800 utanför spelet."""

from __future__ import annotations

from pathlib import Path


def _read_version() -> str:
    try:
        return (Path(__file__).resolve().parent.parent / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        return "0.0.0"


__version__ = _read_version()
