"""Sökvägar och kataloger som verktyget arbetar mot.

Allt som har med Anno 1800:s filsystem att göra samlas här, så att
katalog-, profil- och aktiveringskoden kan testas mot tillfälliga mappar.

Miljövariabler (för test och udda installationer):
  ANNO_MODMANAGER_DOCUMENTS   ersätter Dokument\\Anno 1800
  ANNO_MODMANAGER_MODIO_ROOT  ersätter roten för mod.io (innehåller 4169\)
  ANNO_MODMANAGER_GAME_DIR    ersätter spelmappen (D:\\Steam\\...\\Anno 1800)
  ANNO_MODMANAGER_DATA_DIR    ersätter verktygets user_data-mapp
"""

from __future__ import annotations

import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

MODIO_GAME_ID = "4169"

ENV_DOCUMENTS = "ANNO_MODMANAGER_DOCUMENTS"
ENV_MODIO_ROOT = "ANNO_MODMANAGER_MODIO_ROOT"
ENV_GAME_DIR = "ANNO_MODMANAGER_GAME_DIR"
ENV_DATA_DIR = "ANNO_MODMANAGER_DATA_DIR"


def repo_root() -> Path:
    """Projektmappen (där VERSION och README.md ligger)."""
    return Path(__file__).resolve().parent.parent


def documents_dir() -> Path:
    """Användarens Dokument-mapp (även om den är omdirigerad till OneDrive)."""
    if os.name == "nt":
        try:
            import ctypes

            buffer = ctypes.create_unicode_buffer(260)
            # CSIDL_PERSONAL = 5
            if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buffer) == 0 and buffer.value:
                return Path(buffer.value)
        except (AttributeError, OSError):
            pass
    return Path.home() / "Documents"


def _modio_root_from_globalsettings(local_appdata: Path) -> Path | None:
    path = local_appdata / "mod.io" / "globalsettings.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return None
    root = data.get("RootLocalStoragePath") if isinstance(data, dict) else None
    return Path(root) if isinstance(root, str) and root.strip() else None


def default_modio_root(env: Mapping[str, str] | None = None) -> Path | None:
    """Var mod.io lagrar nedladdade paket (t.ex. C:\\Users\\Public\\mod.io)."""
    env = os.environ if env is None else env
    override = env.get(ENV_MODIO_ROOT)
    if override:
        return Path(override)
    if os.name == "nt":
        local_appdata = env.get("LOCALAPPDATA")
        if local_appdata:
            root = _modio_root_from_globalsettings(Path(local_appdata))
            if root is not None:
                return root
        public = env.get("PUBLIC") or r"C:\Users\Public"
        return Path(public) / "mod.io"
    return None


def steam_game_dir() -> Path | None:
    """Hittar Anno 1800 via Steam-biblioteken, om Steam är installerat."""
    if os.name != "nt":
        return None
    try:
        import winreg
    except ImportError:
        return None
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            steam = Path(winreg.QueryValueEx(key, "SteamPath")[0])
    except OSError:
        return None
    libraries = [steam]
    vdf = steam / "steamapps" / "libraryfolders.vdf"
    try:
        text = vdf.read_text(encoding="utf-8", errors="replace")
    except OSError:
        text = ""
    for match in re.finditer(r'"path"\s+"([^"]+)"', text):
        libraries.append(Path(match.group(1).replace("\\\\", "\\")))
    for library in libraries:
        candidate = library / "steamapps" / "common" / "Anno 1800"
        if (candidate / "Bin" / "Win64" / "Anno1800.exe").is_file():
            return candidate
    return None


def is_frozen() -> bool:
    """True när appen körs som paketerad exe (PyInstaller)."""
    return bool(getattr(sys, "frozen", False))


def exe_dir() -> Path:
    """Mappen där exe-filen ligger (eller projektmappen i utvecklingsläge)."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return repo_root()


def default_data_dir(env: Mapping[str, str] | None = None) -> Path:
    """Verktygets egen mapp för profiler, state och loggar.

    * Utvecklingsläge: user_data\\ i projektmappen.
    * Paketerad och portabel (portable.flag bredvid exe): user_data\\ bredvid exe.
    * Paketerad och installerad: %LOCALAPPDATA%\\AnnoModManager.
    * ANNO_MODMANAGER_DATA_DIR går alltid före.
    """
    env = os.environ if env is None else env
    override = env.get(ENV_DATA_DIR)
    if override:
        return Path(override)
    if is_frozen():
        base = exe_dir()
        if (base / "portable.flag").is_file():
            return base / "user_data"
        local = env.get("LOCALAPPDATA")
        if local:
            return Path(local) / "AnnoModManager"
        return base / "user_data"
    return repo_root() / "user_data"


@dataclass(frozen=True)
class AnnoPaths:
    anno_dir: Path
    modio_game_dir: Path | None
    game_dir: Path | None
    data_dir: Path

    @property
    def user_mods_dir(self) -> Path:
        """Manuella mods: Dokument\\Anno 1800\\mods."""
        return self.anno_dir / "mods"

    @property
    def log_path(self) -> Path:
        return self.anno_dir / "log" / "mod-loader.log"

    @property
    def modio_mods_dir(self) -> Path | None:
        return self.modio_game_dir / "mods" if self.modio_game_dir else None

    @property
    def modio_state_path(self) -> Path | None:
        return self.modio_game_dir / "metadata" / "state.json" if self.modio_game_dir else None

    @property
    def modio_stash_dir(self) -> Path | None:
        """Pausade mod.io-paket: <mod.io>\\4169\\mods_disabled (utanför laddarens sökväg)."""
        return self.modio_game_dir / "mods_disabled" if self.modio_game_dir else None

    @property
    def manual_stash_dir(self) -> Path:
        """Pausade manuella mods: Dokument\\Anno 1800\\mods_disabled."""
        return self.anno_dir / "mods_disabled"

    @property
    def game_mods_dir(self) -> Path | None:
        return self.game_dir / "mods" if self.game_dir else None

    @property
    def profiles_dir(self) -> Path:
        return self.data_dir / "profiles"

    @property
    def backups_dir(self) -> Path:
        return self.data_dir / "backups"

    @property
    def state_path(self) -> Path:
        return self.data_dir / "state.json"


def discover(data_dir: Path | None = None, env: Mapping[str, str] | None = None) -> AnnoPaths:
    """Bygger AnnoPaths från miljön (eller uppgivna miljövariabler)."""
    env = os.environ if env is None else env
    override_docs = env.get(ENV_DOCUMENTS)
    anno_dir = Path(override_docs) if override_docs else documents_dir() / "Anno 1800"
    override_game = env.get(ENV_GAME_DIR)
    game_dir = Path(override_game) if override_game else steam_game_dir()
    root = default_modio_root(env)
    modio_game_dir = root / MODIO_GAME_ID if root else None
    return AnnoPaths(
        anno_dir=anno_dir,
        modio_game_dir=modio_game_dir,
        game_dir=game_dir,
        data_dir=Path(data_dir) if data_dir else default_data_dir(env),
    )
