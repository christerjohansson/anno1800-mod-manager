"""Hjälpare för testerna: bygger ett låtsas- Anno 1800 i en tillfällig mapp."""

from __future__ import annotations

import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from anno_mod_manager.paths import AnnoPaths


def write_modinfo(folder: Path, data: dict | str | bytes) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "modinfo.json"
    if isinstance(data, bytes):
        path.write_bytes(data)
    elif isinstance(data, str):
        path.write_text(data, encoding="utf-8")
    else:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def modinfo(mod_id: str, name: str, **extra: object) -> dict:
    data: dict = {"ModID": mod_id, "ModName": {"English": name}, "Version": "1.0", "Category": {"English": "Misc"}}
    data.update(extra)
    return data


class FakeAnnoTestCase(unittest.TestCase):
    """Basklass som skapar en AnnoPaths mot en tillfällig katalog."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.anno_dir = self.root / "Documents" / "Anno 1800"
        self.user_mods = self.anno_dir / "mods"
        self.modio_dir = self.root / "Public" / "mod.io" / "4169"
        self.modio_mods = self.modio_dir / "mods"
        self.data_dir = self.root / "user_data"
        self.user_mods.mkdir(parents=True)
        (self.modio_dir / "metadata").mkdir(parents=True)
        self.modio_mods.mkdir(parents=True)
        self.paths = AnnoPaths(anno_dir=self.anno_dir, modio_game_dir=self.modio_dir, game_dir=None, data_dir=self.data_dir)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    # -- byggstenar ---------------------------------------------------------

    def add_modio_package(self, package_id: int, title: str, mods: dict[str, dict]) -> None:
        """mods: mappnamn under paketet -> modinfo-dict."""
        package_dir = self.modio_mods / str(package_id)
        package_dir.mkdir(parents=True, exist_ok=True)
        for folder, data in mods.items():
            write_modinfo(package_dir / folder, data)
        state_path = self.modio_dir / "metadata" / "state.json"
        if state_path.exists():
            state = json.loads(state_path.read_text(encoding="utf-8"))
        else:
            state = {"Mods": [], "version": 1}
        state["Mods"].append({"ID": package_id, "PathOnDisk": str(package_dir), "Profile": {"name": title}})
        state_path.write_text(json.dumps(state), encoding="utf-8")

    def add_manual_mod(self, folder: str, data: dict) -> None:
        write_modinfo(self.user_mods / folder, data)

    def add_manual_zip(self, name: str, mods: dict[str, dict]) -> None:
        with zipfile.ZipFile(self.user_mods / name, "w") as archive:
            for folder, data in mods.items():
                archive.writestr(f"{folder}/modinfo.json", json.dumps(data))

    def write_log(self, text: str) -> None:
        log_path = self.anno_dir / "log" / "mod-loader.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text(text, encoding="utf-8")

    def write_state(self, data: dict) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        (self.data_dir / "state.json").write_text(json.dumps(data), encoding="utf-8")
