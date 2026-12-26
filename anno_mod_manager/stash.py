"""Pausmekanismen: flyttar hela paketmappar till mods_disabled och tillbaka.

Aktiveringsfilen (disabledIds) visade sig inte ha någon effekt i Anno 1800
(provat 2026-12-26 med både activations.json och activation.json, i både
Dokument-mappen och spelets mods-mapp, för både mod.io- och manuella mods).

I stället flyttas paketmapparna utanför den mapp laddaren skannar:

    mod.io-paket:   <mod.io>\\4169\\mods\\<id>          <->  <mod.io>\\4169\\mods_disabled\\<id>
    manuella mods:  Dokument\\Anno 1800\\mods\\<namn>   <->  Dokument\\Anno 1800\\mods_disabled\\<namn>

Inget raderas, inget laddas ner på nytt (mod.io rör inte mappen så länge
state.json är orörd) och allt kan flyttas tillbaka. Begränsningen är att
pausning gäller hela paket, inte enskilda undermods.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from .catalog import Catalog, Package
from .models import SOURCE_MODIO
from .paths import AnnoPaths
from .profiles import Profile, Resolution


@dataclass
class StashPlan:
    pause: list[Package] = field(default_factory=list)
    restore: list[Package] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def empty(self) -> bool:
        return not self.pause and not self.restore


@dataclass
class StashResult:
    paused: list[str] = field(default_factory=list)
    restored: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)


def _stash_dir(paths: AnnoPaths, package: Package) -> Path:
    if package.source == SOURCE_MODIO:
        assert paths.modio_stash_dir is not None
        return paths.modio_stash_dir
    return paths.manual_stash_dir


def _live_dir(paths: AnnoPaths, package: Package) -> Path:
    if package.source == SOURCE_MODIO:
        assert paths.modio_mods_dir is not None
        return paths.modio_mods_dir
    return paths.user_mods_dir


def package_wanted_on(profile: Profile, package: Package, resolution: Resolution) -> bool:
    """Ska paketet vara påslaget enligt profilen (innan hänsyn till disabledMods)?"""
    selected = package.key in profile.packages
    on = selected if profile.base == "none" else not selected
    if not on and any(mod_id in profile.extra_mods and mod_id in resolution.enabled for mod_id in package.mod_ids):
        # Pausning gäller hela paketet; en enskild mod i extraMods räcker för att paketet ska få vara kvar.
        on = True
    return on


def plan(profile: Profile, catalog: Catalog, resolution: Resolution) -> StashPlan:
    """Räknar ut vilka paket som ska pausas respektive återaktiveras."""
    result = StashPlan()
    disabled = set(profile.disabled_mods)
    for package in catalog.sorted_packages():
        want_on = package_wanted_on(profile, package, resolution)
        if want_on and package.mod_ids and all(mod_id in disabled for mod_id in package.mod_ids):
            want_on = False
            result.notes.append(f"{package.title} ({package.key}) pausas eftersom alla dess mods står i disabledMods.")
        elif want_on and any(mod_id in disabled for mod_id in package.mod_ids):
            off = [mod_id for mod_id in package.mod_ids if mod_id in disabled]
            result.notes.append(
                f"disabledMods kan inte tillämpas på {package.title} ({package.key}): {', '.join(off)} laddas ändå – "
                "pausa hela paketet eller stäng av dess paket i profilen i stället."
            )
        if want_on:
            if package.stashed:
                result.restore.append(package)
        elif not package.stashed:
            result.pause.append(package)
    return result


def apply_plan(paths: AnnoPaths, catalog: Catalog, stash_plan: StashPlan) -> StashResult:
    """Utför flyttarna. Inget ändras för paket där käll- eller målmapp saknas/redan finns."""
    result = StashResult()
    for package, move_to_stash in [(p, True) for p in stash_plan.pause] + [(p, False) for p in stash_plan.restore]:
        source = package.path
        target = (_stash_dir(paths, package) if move_to_stash else _live_dir(paths, package)) / package.folder
        if not source.exists():
            # Manuella mods kan vara zip-filer, mod.io-paket är alltid mappar.
            result.problems.append(f"Hoppar över {package.title} ({package.key}): källan saknas: {source}")
            continue
        if target.exists():
            result.problems.append(f"Hoppar över {package.title} ({package.key}): målet finns redan: {target}")
            continue
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            os.rename(source, target)
        except OSError as exc:
            result.problems.append(f"Kunde inte flytta {package.title} ({package.key}): {exc}")
            continue
        if move_to_stash:
            result.paused.append(package.key)
        else:
            result.restored.append(package.key)
    return result


def restore_all(paths: AnnoPaths, catalog: Catalog) -> StashResult:
    """Flyttar tillbaka alla pausade paket."""
    restore = [package for package in catalog.sorted_packages() if package.stashed]
    return apply_plan(paths, catalog, StashPlan(restore=restore))
