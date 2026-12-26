"""Aktiveringsfilen: Anno 1800:s egen lista över avstängda ModIDs.

Laddaren i Anno1800.exe känner till filen activations.json med nyckeln
disabledIds. Filen ligger i Dokument\\Anno 1800\\mods och påverkar vilka mods
som hoppas över vid nästa uppstart. Modsen ligger kvar installerad och allt
går att ångra genom att ta bort filen eller tömma listan.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

ACTIVATION_FILENAME = "activations.json"
DISABLED_KEY = "disabledIds"
GAME_PROCESS = "Anno1800.exe"


class ActivationError(RuntimeError):
    """Aktiveringsfilen kunde inte läsas eller skrivas på ett säkert sätt."""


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


def activation_path(user_mods_dir: Path) -> Path:
    return Path(user_mods_dir) / ACTIVATION_FILENAME


def read_document(path: Path) -> dict | None:
    """Filens innehåll som dict, eller None om filen inte finns."""
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise ActivationError(f"Kunde inte läsa {path}: {exc}") from exc
    if not text.strip():
        return {}
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ActivationError(f"{path} är inte giltig JSON ({exc.msg}, rad {exc.lineno}). Filen lämnas orörd.") from exc
    if not isinstance(data, dict):
        raise ActivationError(f"{path} innehåller inte ett JSON-objekt. Filen lämnas orörd.")
    return data


def _ids_from_document(doc: dict | None) -> list[str]:
    if not doc:
        return []
    ids = doc.get(DISABLED_KEY, [])
    if not isinstance(ids, list):
        raise ActivationError(f"Nyckeln {DISABLED_KEY} i aktiveringsfilen är inte en lista.")
    return [item for item in ids if isinstance(item, str) and item.strip()]


def read_disabled(path: Path) -> list[str]:
    """Avstängda ModIDs enligt filen (tom lista om filen saknas)."""
    return _ids_from_document(read_document(path))


@dataclass(frozen=True)
class WriteResult:
    path: Path
    backup: Path | None
    created: bool
    previous_ids: list[str]
    written_ids: list[str]


def _backup(path: Path, backup_dir: Path) -> Path:
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    target = backup_dir / f"activations-{stamp}.json"
    counter = 1
    while target.exists():
        target = backup_dir / f"activations-{stamp}-{counter}.json"
        counter += 1
    shutil.copy2(path, target)
    return target


def write_disabled(path: Path, disabled_ids: list[str] | set[str], *, backup_dir: Path | None = None) -> WriteResult:
    """Skriver disabledIds till aktiveringsfilen.

    Andra nycklar som redan finns i filen behålls. Finns en tidigare fil sparas
    en kopia i backup_dir innan den skrivs över.
    """
    path = Path(path)
    ids = sorted({str(item).strip() for item in disabled_ids if str(item).strip()})
    existed = path.exists()
    doc = read_document(path) or {}
    previous = _ids_from_document(doc)
    doc = dict(doc)
    doc[DISABLED_KEY] = ids
    backup = _backup(path, Path(backup_dir)) if existed and backup_dir is not None else None
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return WriteResult(path=path, backup=backup, created=not existed, previous_ids=previous, written_ids=ids)


def clear_disabled(path: Path, *, backup_dir: Path | None = None) -> bool:
    """Tar bort disabledIds ur aktiveringsfilen.

    Returnerar True om filen togs bort helt (den innehöll inget annat), annars False.
    """
    path = Path(path)
    doc = read_document(path)
    if doc is None:
        return False
    if path.exists() and backup_dir is not None:
        _backup(path, Path(backup_dir))
    doc = dict(doc)
    doc.pop(DISABLED_KEY, None)
    if not doc:
        path.unlink()
        return True
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return False
