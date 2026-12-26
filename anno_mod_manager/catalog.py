"""Inventerar installerade mods: mod.io-paket och manuella mods.

Två källor läses:
  * mod.io:  <mod.io>/4169/mods/<paketid>/...  (paketlistan kommer från metadata/state.json)
  * manuella: Dokument\\Anno 1800\\mods\\<mapp eller zip>

Varje paket/mapp blir ett "paket" med en nyckel:
  * mod.io-paket:  str(id), t.ex. "3227009"
  * manuella:      "manual:<mappnamn>", t.ex. "manual:[Misc] No Snow and Rain"

Inuti ett paket kan det finnas flera mods (undermods), var och en med eget ModID.
"""

from __future__ import annotations

import html
import json
import zipfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from .modinfo import ModInfoError, load_json_lenient, mod_from_modinfo
from .models import MANUAL_PREFIX, SOURCE_MANUAL, SOURCE_MODIO, ModEntry
from .paths import AnnoPaths


@dataclass(frozen=True)
class Package:
    """Ett mod.io-paket eller en manuell mod (mapp eller zip).

    `stashed` är True när paketet ligger i mods_disabled och alltså är pausat
    (osynligt för laddaren). `path` är då sökvägen i pausmappen.
    """

    key: str
    source: str
    title: str
    folder: str
    path: Path
    mod_ids: tuple[str, ...] = ()
    stashed: bool = False


@dataclass(frozen=True)
class ScanError:
    """Ett modinfo.json som inte gick att läsa."""

    package_key: str
    path: str
    message: str


@dataclass
class Catalog:
    """Allt som är installerat.

    Samma ModID kan finnas i flera paket: mod.io-paket buntar ofta in delade
    bibliotek (t.ex. shared-pools-and-definitions) och Jakob-paketen delar
    undermods. Laddaren laddar bara en kopia per ModID. Därför är `mods` en
    post per ModID (den första som påträffades) medan `providers` visar alla
    paket som innehåller ModID:t. Varje pakets `mod_ids` listar allt paketet
    bidrar med, även sådant som andra paket också har.
    """

    packages: dict[str, Package] = field(default_factory=dict)
    mods: dict[str, ModEntry] = field(default_factory=dict)
    providers: dict[str, tuple[str, ...]] = field(default_factory=dict)
    errors: list[ScanError] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def duplicates(self) -> list[str]:
        """ModIDs som finns i mer än ett paket."""
        return sorted(mod_id for mod_id, keys in self.providers.items() if len(keys) > 1)

    def package_of(self, mod_id: str) -> Package | None:
        keys = self.providers.get(mod_id)
        return self.packages.get(keys[0]) if keys else None

    def provider_packages(self, mod_id: str) -> list[Package]:
        return [self.packages[key] for key in self.providers.get(mod_id, ()) if key in self.packages]

    def sorted_packages(self) -> list[Package]:
        return sorted(self.packages.values(), key=lambda p: p.title.casefold())

    def dependents_of(self, mod_id: str) -> list[ModEntry]:
        """Andra mods som kräver det angivna ModID:t."""
        return [m for m in self.mods.values() if m.mod_id != mod_id and mod_id in m.dependencies]


def scan(paths: AnnoPaths) -> Catalog:
    """Skannar båda modkällorna och bygger en katalog."""
    catalog = Catalog()
    mods_dir = paths.modio_mods_dir
    if mods_dir is not None and mods_dir.is_dir():
        _scan_modio(paths, catalog)
    elif mods_dir is not None:
        catalog.warnings.append(f"mod.io-mappen saknas: {mods_dir}")
    if paths.user_mods_dir.is_dir():
        _scan_manual_dir(paths.user_mods_dir, catalog)
    else:
        catalog.warnings.append(f"Manuella mods-mappen saknas: {paths.user_mods_dir}")
    if paths.manual_stash_dir.is_dir():
        _scan_manual_dir(paths.manual_stash_dir, catalog, stashed=True)
    game_mods_dir = paths.game_mods_dir
    if game_mods_dir is not None and game_mods_dir.is_dir():
        _scan_manual_dir(game_mods_dir, catalog)
    return catalog


# --------------------------------------------------------------------------- mod.io


def _clean_title(text: str) -> str:
    return " ".join(html.unescape(text).split())


def _read_modio_state(paths: AnnoPaths) -> list[dict]:
    state_path = paths.modio_state_path
    if state_path is None:
        return []
    try:
        data = json.loads(state_path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return []
    entries = data.get("Mods") if isinstance(data, dict) else None
    return [entry for entry in entries if isinstance(entry, dict)] if isinstance(entries, list) else []


def _scan_modio(paths: AnnoPaths, catalog: Catalog) -> None:
    mods_dir = paths.modio_mods_dir
    assert mods_dir is not None
    seen_folders: set[str] = set()
    stash_dir = paths.modio_stash_dir
    for entry in _read_modio_state(paths):
        raw_id = entry.get("ID")
        if not isinstance(raw_id, int):
            continue
        key = str(raw_id)
        raw_path = entry.get("PathOnDisk")
        folder = Path(raw_path) if isinstance(raw_path, str) and raw_path.strip() else mods_dir / key
        stashed_folder = stash_dir / key if stash_dir is not None else None
        profile = entry.get("Profile") if isinstance(entry.get("Profile"), dict) else {}
        title = _clean_title(str(profile.get("name") or "")) or folder.name
        stashed = False
        if folder.is_dir():
            if stashed_folder is not None and stashed_folder.is_dir():
                catalog.warnings.append(f"Paket {key} ({title}) finns i både mods och mods_disabled – använder mods.")
            seen_folders.add(folder.name.casefold())
        elif stashed_folder is not None and stashed_folder.is_dir():
            folder, stashed = stashed_folder, True
        else:
            catalog.warnings.append(f"Paket {key} ({title}) är registrerat men mappen saknas: {folder}")
            continue
        _scan_package_folder(catalog, key, SOURCE_MODIO, title, folder, stashed=stashed)

    # Mappar som finns på disk men saknas i state.json (t.ex. om metadata saknas).
    for child in sorted(mods_dir.iterdir(), key=lambda p: p.name.casefold()):
        if not child.is_dir() or child.name.startswith(".") or child.name.casefold() in seen_folders:
            continue
        catalog.warnings.append(f"Mappen {child.name} finns i mods men saknas i mod.io:s state.json – läses ändå.")
        _scan_package_folder(catalog, child.name, SOURCE_MODIO, child.name, child)
    if stash_dir is not None and stash_dir.is_dir():
        for child in sorted(stash_dir.iterdir(), key=lambda p: p.name.casefold()):
            if not child.is_dir() or child.name in catalog.packages or child.name.startswith("."):
                continue
            catalog.warnings.append(f"Pausmappen mods_disabled\\{child.name} saknas i mod.io:s state.json – läses ändå som pausad.")
            _scan_package_folder(catalog, child.name, SOURCE_MODIO, child.name, child, stashed=True)


def _scan_package_folder(catalog: Catalog, key: str, source: str, title: str, folder: Path, *, stashed: bool = False) -> None:
    mod_ids: list[str] = []
    for info_path in sorted(folder.rglob("modinfo.json")):
        mod_dir = info_path.parent
        try:
            data = load_json_lenient(info_path.read_bytes())
        except (OSError, ModInfoError) as exc:
            catalog.errors.append(ScanError(key, str(info_path), str(exc)))
            continue
        mod = mod_from_modinfo(
            data,
            package_key=key,
            source=source,
            path=mod_dir,
            fallback_id=mod_dir.name if mod_dir != folder else folder.name,
            fallback_name=mod_dir.name,
        )
        if mod.mod_id not in mod_ids:
            mod_ids.append(mod.mod_id)
        _register_mod(catalog, mod)
    catalog.packages[key] = Package(
        key=key, source=source, title=title, folder=folder.name, path=folder, mod_ids=tuple(mod_ids), stashed=stashed
    )
    if not mod_ids and not any(e.package_key == key for e in catalog.errors):
        catalog.warnings.append(f"Paketet {title} ({key}) innehåller ingen läsbar modinfo.json.")


def _register_mod(catalog: Catalog, mod: ModEntry) -> None:
    """Lägger till en mod. Samma ModID i flera paket är normalt (delade mods)."""
    mod_id = mod.mod_id
    if mod_id not in catalog.mods:
        catalog.mods[mod_id] = mod
    keys = catalog.providers.get(mod_id, ())
    if mod.package_key not in keys:
        catalog.providers[mod_id] = keys + (mod.package_key,)


# --------------------------------------------------------------------------- manuella


def _scan_manual_dir(mods_dir: Path, catalog: Catalog, *, stashed: bool = False) -> None:
    for child in sorted(mods_dir.iterdir(), key=lambda p: p.name.casefold()):
        name = child.name
        if name.startswith("."):
            continue
        if name.startswith("-"):
            catalog.warnings.append(f"Hoppar över '{name}': inledande '-' gör att laddaren själv stänger av den.")
            continue
        key = MANUAL_PREFIX + name
        if key in catalog.packages:
            where = "pausmappen" if stashed else "en annan modsmapp"
            catalog.warnings.append(f"'{name}' finns redan (annan kopia används) – hoppar över kopian i {where}.")
            continue
        if child.is_dir():
            before = len(catalog.errors)
            _scan_package_folder(catalog, key, SOURCE_MANUAL, name, child, stashed=stashed)
            if not catalog.packages[key].mod_ids and len(catalog.errors) == before:
                catalog.warnings.append(f"Ingen modinfo.json hittades i den manuella mappen '{name}'.")
        elif child.is_file() and child.suffix.lower() == ".zip":
            _scan_manual_zip(child, catalog, stashed=stashed)


def _scan_manual_zip(zip_path: Path, catalog: Catalog, *, stashed: bool = False) -> None:
    key = MANUAL_PREFIX + zip_path.name
    mod_ids: list[str] = []
    try:
        with zipfile.ZipFile(zip_path) as archive:
            members = sorted(
                info.filename
                for info in archive.infolist()
                if not info.is_dir()
                and info.filename.rsplit("/", 1)[-1].lower() == "modinfo.json"
                and not info.filename.startswith("__MACOSX/")
            )
            for member in members:
                inner_dir = PurePosixPath(member).parent.name
                try:
                    data = load_json_lenient(archive.read(member))
                except (OSError, ModInfoError, zipfile.BadZipFile) as exc:
                    catalog.errors.append(ScanError(key, f"{zip_path}\\{member}", str(exc)))
                    continue
                mod = mod_from_modinfo(
                    data,
                    package_key=key,
                    source=SOURCE_MANUAL,
                    path=zip_path,
                    fallback_id=inner_dir or zip_path.stem,
                    fallback_name=inner_dir or zip_path.stem,
                )
                if mod.mod_id not in mod_ids:
                    mod_ids.append(mod.mod_id)
                _register_mod(catalog, mod)
    except (OSError, zipfile.BadZipFile) as exc:
        catalog.warnings.append(f"Zip-filen {zip_path.name} kunde inte läsas: {exc}")
        return
    catalog.packages[key] = Package(
        key=key, source=SOURCE_MANUAL, title=zip_path.name, folder=zip_path.name, path=zip_path, mod_ids=tuple(mod_ids), stashed=stashed
    )
