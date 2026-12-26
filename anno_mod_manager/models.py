"""Datamodeller som delas mellan modulerna."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

MANUAL_PREFIX = "manual:"
SOURCE_MODIO = "mod.io"
SOURCE_MANUAL = "manual"


@dataclass(frozen=True)
class ModEntry:
    """En enskild mod, dvs. ett modinfo.json som laddaren kan aktivera."""

    mod_id: str
    name: str
    version: str
    category: str
    creator: str
    package_key: str
    path: Path
    source: str
    dependencies: tuple[str, ...] = ()
    load_after: tuple[str, ...] = ()
    incompatible: tuple[str, ...] = ()
