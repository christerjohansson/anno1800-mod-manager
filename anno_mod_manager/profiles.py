"""Profiler: vilka paket och mods som ska vara på, samt kontroll av dem.

En profil är en JSON-fil i user_data/profiles/<slug>.json:

    {
      "format": 1,
      "slug": "core",
      "title": "CORE – kärnan",
      "description": "...",
      "base": "none",                 // "none": bara det som listas är på
                                      // "all":  allt är på utom det som listas
      "packages": ["3211314", ...],   // paket som slås PÅ (base=none) eller AV (base=all)
      "extraMods": ["modid"],         // enskilda ModIDs som slås på utöver paketen
      "disabledMods": ["modid"]       // enskilda ModIDs som alltid slås av
    }

Ordningen är: bas -> paket -> extraMods -> disabledMods. disabledMods vinner alltså
alltid, och extraMods kan slå på en enskild undermod i ett paket som annars är av.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from .catalog import Catalog

FORMAT = 1
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,39}$")
BASES = ("none", "all")


class ProfileError(ValueError):
    """Ogiltig eller saknad profil."""


def _uniq(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


@dataclass
class Profile:
    slug: str
    title: str
    description: str = ""
    base: str = "none"
    packages: list[str] = field(default_factory=list)
    extra_mods: list[str] = field(default_factory=list)
    disabled_mods: list[str] = field(default_factory=list)

    def validate(self) -> None:
        if not SLUG_RE.match(self.slug):
            raise ProfileError(f"Ogiltigt profilnamn '{self.slug}': använd a-z, 0-9, '-' och '_' (max 40 tecken).")
        if not self.title.strip():
            raise ProfileError("Profilen måste ha en titel.")
        if self.base not in BASES:
            raise ProfileError(f"Ogiltig bas '{self.base}': välj 'none' eller 'all'.")
        for name in ("packages", "extra_mods", "disabled_mods"):
            value = getattr(self, name)
            if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
                raise ProfileError(f"Fältet {name} måste vara en lista med textvärden.")
        self.packages = _uniq([p.strip() for p in self.packages if p.strip()])
        self.extra_mods = _uniq([m.strip() for m in self.extra_mods if m.strip()])
        self.disabled_mods = _uniq([m.strip() for m in self.disabled_mods if m.strip()])

    def to_dict(self) -> dict:
        return {
            "format": FORMAT,
            "slug": self.slug,
            "title": self.title,
            "description": self.description,
            "base": self.base,
            "packages": list(self.packages),
            "extraMods": list(self.extra_mods),
            "disabledMods": list(self.disabled_mods),
        }

    @classmethod
    def from_dict(cls, data: object) -> "Profile":
        if not isinstance(data, dict):
            raise ProfileError("Profilen måste vara ett JSON-objekt.")
        version = data.get("format", FORMAT)
        if version != FORMAT:
            raise ProfileError(f"Profilformat {version} stöds inte (förväntar {FORMAT}).")
        profile = cls(
            slug=str(data.get("slug") or "").strip().lower(),
            title=str(data.get("title") or "").strip(),
            description=str(data.get("description") or "").strip(),
            base=str(data.get("base") or "none"),
            packages=data.get("packages") or [],
            extra_mods=data.get("extraMods") or [],
            disabled_mods=data.get("disabledMods") or [],
        )
        profile.validate()
        return profile


class ProfileStore:
    """Läser och skriver profiler i en mapp."""

    def __init__(self, profiles_dir: Path):
        self.dir = Path(profiles_dir)
        self.errors: list[str] = []

    def path_for(self, slug: str) -> Path:
        if not SLUG_RE.match(slug):
            raise ProfileError(f"Ogiltigt profilnamn '{slug}'.")
        return self.dir / f"{slug}.json"

    def exists(self, slug: str) -> bool:
        try:
            return self.path_for(slug).is_file()
        except ProfileError:
            return False

    def list(self) -> list[Profile]:
        self.errors = []
        profiles: list[Profile] = []
        if not self.dir.is_dir():
            return profiles
        for path in sorted(self.dir.glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8-sig"))
                profile = Profile.from_dict(data)
            except (OSError, json.JSONDecodeError) as exc:
                self.errors.append(f"{path.name}: {exc}")
                continue
            except ProfileError as exc:
                self.errors.append(f"{path.name}: {exc}")
                continue
            profiles.append(profile)
        return sorted(profiles, key=lambda p: p.title.casefold())

    def load(self, slug: str) -> Profile:
        path = self.path_for(slug)
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except FileNotFoundError as exc:
            raise ProfileError(f"Profilen '{slug}' finns inte.") from exc
        except (OSError, json.JSONDecodeError) as exc:
            raise ProfileError(f"Kunde inte läsa profilen '{slug}': {exc}") from exc
        return Profile.from_dict(data)

    def save(self, profile: Profile) -> Path:
        profile.validate()
        path = self.path_for(profile.slug)
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(profile.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, path)
        return path

    def delete(self, slug: str) -> bool:
        path = self.path_for(slug)
        if not path.is_file():
            return False
        path.unlink()
        return True


# --------------------------------------------------------------------------- upplösning


@dataclass(frozen=True)
class Problem:
    severity: str  # "error" | "warning"
    kind: str
    message: str
    mod_id: str = ""
    other: str = ""


@dataclass
class Resolution:
    enabled: set[str]
    disabled: set[str]
    problems: list[Problem] = field(default_factory=list)

    @property
    def errors(self) -> list[Problem]:
        return [p for p in self.problems if p.severity == "error"]

    @property
    def warnings(self) -> list[Problem]:
        return [p for p in self.problems if p.severity == "warning"]


def _label(catalog: Catalog, mod_id: str) -> str:
    mod = catalog.mods.get(mod_id)
    return f"{mod.name} ({mod_id})" if mod else mod_id


def resolve(profile: Profile, catalog: Catalog) -> Resolution:
    """Räknar ut exakt vilka ModIDs som blir på respektive av, och vilka problem det ger.

    Samma ModID kan finnas i flera paket. Den är på så länge minst ett paket
    som innehåller den är på (och den inte är avstängd med disabledMods).
    """
    all_ids = set(catalog.mods)
    problems: list[Problem] = []
    selected: set[str] = set()

    for key in profile.packages:
        package = catalog.packages.get(key)
        if package is None:
            problems.append(Problem("warning", "unknown-package", f"Paketet '{key}' i profilen finns inte installerat.", other=key))
        else:
            selected.add(key)

    if profile.base == "none":
        enabled: set[str] = set()
        for key in selected:
            enabled.update(catalog.packages[key].mod_ids)
    else:
        # base=all: paketen i listan slås av. En delad mod blir bara av om
        # samtliga paket som innehåller den är avstängda.
        enabled = {mod_id for mod_id in all_ids if not set(catalog.providers.get(mod_id, ())) <= selected}

    for mod_id in profile.extra_mods:
        if mod_id in all_ids:
            enabled.add(mod_id)
        else:
            problems.append(Problem("warning", "unknown-mod", f"extraMods: ModID '{mod_id}' finns inte installerat.", mod_id=mod_id))
    for mod_id in profile.disabled_mods:
        if mod_id in all_ids:
            enabled.discard(mod_id)
        else:
            problems.append(Problem("warning", "unknown-mod", f"disabledMods: ModID '{mod_id}' finns inte installerat.", mod_id=mod_id))

    disabled = all_ids - enabled

    # Saknade beroenden.
    for mod_id in sorted(enabled):
        mod = catalog.mods[mod_id]
        for dep in mod.dependencies:
            if dep == mod_id or dep in enabled:
                continue
            if dep not in all_ids:
                # Går inte att åtgärda i profilen – laddaren hoppar över moden med en varning.
                problems.append(
                    Problem("warning", "missing-dependency", f"{mod.name} ({mod_id}) kräver {dep}, som inte är installerat. Laddaren hoppar över moden.", mod_id=mod_id, other=dep)
                )
            elif dep in profile.disabled_mods:
                problems.append(
                    Problem("error", "dependency-disabled", f"{mod.name} ({mod_id}) kräver {_label(catalog, dep)}, som är avstängt med disabledMods.", mod_id=mod_id, other=dep)
                )
            else:
                titles = ", ".join(f"'{p.title}' ({p.key})" for p in catalog.provider_packages(dep)) or "okänt paket"
                problems.append(
                    Problem("error", "dependency-disabled", f"{mod.name} ({mod_id}) kräver {_label(catalog, dep)}, men paketet som innehåller det är inte påslaget: {titles}.", mod_id=mod_id, other=dep)
                )

    # Inkompatibiliteter, en gång per par.
    seen_pairs: set[tuple[str, str]] = set()
    for mod_id in sorted(enabled):
        mod = catalog.mods[mod_id]
        for other in mod.incompatible:
            if other == mod_id or other not in enabled:
                continue
            pair = tuple(sorted((mod_id, other)))
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)
            problems.append(
                Problem("error", "incompatible", f"{mod.name} ({mod_id}) är inkompatibel med {_label(catalog, other)}.", mod_id=mod_id, other=other)
            )

    return Resolution(enabled=enabled, disabled=disabled, problems=problems)


def add_missing_dependencies(profile: Profile, catalog: Catalog) -> list[str]:
    """Slår på paket/mods som saknas för att beroenden ska gå ihop. Ändrar profilen i minnet.

    Returnerar en lista med vad som ändrades (tom om inget behövdes).
    """
    changes: list[str] = []
    for _ in range(50):
        resolution = resolve(profile, catalog)
        missing = [p for p in resolution.errors if p.kind in ("missing-dependency", "dependency-disabled")]
        progressed = False
        for problem in missing:
            dep = problem.other
            if dep not in catalog.mods:
                continue
            if dep in profile.disabled_mods:
                profile.disabled_mods.remove(dep)
                changes.append(f"tar bort {dep} ur disabledMods (behövs av {problem.mod_id})")
                progressed = True
            elif dep not in profile.extra_mods and dep not in resolve(profile, catalog).enabled:
                profile.extra_mods.append(dep)
                changes.append(f"lägger till {dep} i extraMods (behövs av {problem.mod_id})")
                progressed = True
        if not progressed:
            break
    return changes
