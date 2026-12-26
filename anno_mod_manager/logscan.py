"""Tolkar Anno 1800:s mod-loader.log.

Loggen skrivs av laddaren vid varje uppstart:

    [2026-12-26 17:06:44.017] [info] Load mods
    [2026-12-26 17:06:45.400] [info] Load [AddOn] Green Energy (1.7, Green Energy) from C:\\...
    ...
    [2026-12-26 17:21:10.000] [info] Loading complete

En session börjar vid "Load mods" och slutar vid "Loading complete" (eller när
nästa "Load mods" dyker upp). Vi använder den sista sessionen för att
kontrollera att en tillämpad profil fick effekt.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .profiles import Resolution

LINE_RE = re.compile(r"^\[(?P<ts>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}(?:\.\d+)?)\] \[(?P<level>[A-Za-z]+)\] (?P<msg>.*)$")


@dataclass(frozen=True)
class LoggedMod:
    mod_id: str
    name: str
    version: str
    path: str
    line_no: int


@dataclass
class LogSession:
    started: str | None = None
    complete: bool = False
    no_active_mods: bool = False
    loaded: dict[str, LoggedMod] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    line_count: int = 0


def parse_load_message(message: str) -> tuple[str, str, str, str] | None:
    """Plockar isär "Load <namn> (<version>, <ModID>) from <sökväg>".

    Namn, version och ModID kan själva innehålla parenteser, t.ex.
    "Load [Gameplay] Warehouse Loading Ramps (x2) (1.0, Warehouse Loading Ramps (x2)) from …".
    Därför delas raden från höger: sista ", " skiljer version från ModID.
    """
    if not message.startswith("Load ") or " from " not in message:
        return None
    head, _, path = message[len("Load "):].rpartition(" from ")
    if not head.endswith(")"):
        return None
    inside = head[:-1]
    comma = inside.rfind(", ")
    if comma < 0:
        return None
    before, mod_id = inside[:comma], inside[comma + 2:].strip()
    name, bracket, version = before.rpartition(" (")
    if not bracket or not mod_id.strip():
        return None
    return name.strip(), version.strip(), mod_id.strip(), path.strip()


def parse_log(path: Path) -> LogSession | None:
    """Returnerar den sista laddningssessionen i loggen, eller None om ingen finns."""
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    return parse_log_text(text)


def parse_log_text(text: str) -> LogSession | None:
    session: LogSession | None = None
    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.rstrip("\r")
        match = LINE_RE.match(line)
        if match is None:
            continue
        message = match.group("msg")
        level = match.group("level").lower()
        if message == "Load mods":
            session = LogSession(started=match.group("ts"))
            continue
        if session is None:
            continue
        session.line_count += 1
        if message == "Loading complete":
            session.complete = True
        elif message in ("No active mods available", "Unload all mods"):
            if message == "No active mods available":
                session.no_active_mods = True
        elif message.startswith("Load "):
            parsed = parse_load_message(message)
            if parsed is not None:
                name, version, mod_id, mod_path = parsed
                session.loaded.setdefault(mod_id, LoggedMod(mod_id, name, version, mod_path, line_no))
        elif level in ("warning", "warn"):
            session.warnings.append(message)
        elif level == "error":
            session.errors.append(message)
    return session


@dataclass
class Verification:
    expected_enabled: set[str]
    missing: list[str]
    unexpected: list[str]
    ok: bool


def verify_session(session: LogSession, resolution: Resolution) -> Verification:
    """Jämför loggens laddade ModIDs med vad profilen förväntar sig."""
    loaded = set(session.loaded)
    missing = sorted(resolution.enabled - loaded)
    unexpected = sorted(loaded & resolution.disabled)
    ok = session.complete and not missing and not unexpected
    return Verification(expected_enabled=set(resolution.enabled), missing=missing, unexpected=unexpected, ok=ok)
