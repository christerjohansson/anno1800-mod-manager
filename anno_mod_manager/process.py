"""Kontrollerar om Anno 1800 körs."""

from __future__ import annotations

import os
import subprocess

GAME_PROCESS = "Anno1800.exe"


def is_game_running() -> bool:
    """True om Anno 1800 verkar köra just nu."""
    if os.name != "nt":
        return False
    try:
        result = subprocess.run(
            ["tasklist", "/FI", f"IMAGENAME eq {GAME_PROCESS}", "/NH"],
            capture_output=True,
            timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError):
        return False
    # tasklist skriver i konsolens teckenkodning (inte alltid UTF-8), men
    # processnamnet är alltid ASCII – jämför råa bytes så slipper vi avkoda.
    return GAME_PROCESS.lower().encode("ascii") in (result.stdout or b"").lower()
