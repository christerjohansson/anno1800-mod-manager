"""API-lager mellan webbgränssnittet och kärnan.

Varje publik metod returnerar ett JSON-vänligt dict. Fel fångas och
returneras som {"ok": False, "error": ..., "message": ...} så att
gränssnittet kan visa dem utan att krascha. Metoderna anropas från
JavaScript via window.pywebview.api.<metod>(...) (pywebview) eller direkt
från testerna.
"""

from __future__ import annotations

import functools
import re
import time
from typing import Callable

from . import __version__
from .builtin import ensure_profiles
from .catalog import Catalog, scan
from .logscan import parse_log, verify_session
from .paths import AnnoPaths, discover
from .process import is_game_running
from .profiles import Profile, ProfileError, ProfileStore, Resolution, add_missing_dependencies, resolve
from .stash import apply_plan, package_wanted_on, plan as plan_stash, restore_all
from .state import StateStore


def _guard(method: Callable) -> Callable:
    @functools.wraps(method)
    def wrapper(self: "Api", *args: object, **kwargs: object) -> dict:
        try:
            return method(self, *args, **kwargs)
        except ProfileError as exc:
            return {"ok": False, "error": "profile", "message": str(exc)}
        except OSError as exc:
            return {"ok": False, "error": "io", "message": str(exc)}
        except Exception as exc:  # noqa: BLE001 – gränssnittet ska aldrig krascha på ett undantag
            return {"ok": False, "error": "unexpected", "message": f"{type(exc).__name__}: {exc}"}

    return wrapper


def _problem_dict(problem) -> dict:
    return {"severity": problem.severity, "kind": problem.kind, "message": problem.message, "modId": problem.mod_id, "other": problem.other}


def _mod_dict(mod) -> dict:
    return {
        "id": mod.mod_id,
        "name": mod.name,
        "version": mod.version,
        "category": mod.category,
        "creator": mod.creator,
        "dependencies": list(mod.dependencies),
        "incompatible": list(mod.incompatible),
    }


class Api:
    """Metoderna här är gränssnittets hela kontaktyta mot Python."""

    def __init__(self, paths: AnnoPaths | None = None):
        self.paths = paths or discover()
        self.store = ProfileStore(self.paths.profiles_dir)
        self.state = StateStore(self.paths.state_path)
        ensure_profiles(self.store, self.state)

    # ------------------------------------------------------------------ internt

    def _applied(self) -> dict | None:
        applied = self.state.load().get("applied")
        return applied if isinstance(applied, dict) else None

    def _load(self, slug: str) -> Profile:
        return self.store.load(slug)

    def _state_payload(self, profile: Profile, catalog: Catalog) -> dict:
        resolution = resolve(profile, catalog)
        stash_plan = plan_stash(profile, catalog, resolution)
        package_problems: dict[str, list[dict]] = {}
        for problem in resolution.problems:
            for key in catalog.providers.get(problem.mod_id, ()):
                package_problems.setdefault(key, []).append(_problem_dict(problem))
            if problem.other:
                for key in catalog.providers.get(problem.other, ()):
                    if key != problem.mod_id:
                        package_problems.setdefault(key, [])
        package_notes: dict[str, list[str]] = {}
        for note in stash_plan.notes:
            match = re.search(r"\(([^()]+)\)", note)
            if match:
                package_notes.setdefault(match.group(1), []).append(note)

        packages = []
        for package in catalog.sorted_packages():
            mods = [catalog.mods[mod_id] for mod_id in package.mod_ids if mod_id in catalog.mods]
            packages.append(
                {
                    "key": package.key,
                    "title": package.title,
                    "source": package.source,
                    "folder": package.folder,
                    "stashed": package.stashed,
                    "selected": package.key in profile.packages,
                    "wantedOn": package_wanted_on(profile, package, resolution),
                    "modCount": len(package.mod_ids),
                    "mods": [_mod_dict(mod) for mod in mods],
                    "problems": package_problems.get(package.key, []),
                    "notes": package_notes.get(package.key, []),
                }
            )

        selected_existing = sum(1 for key in profile.packages if key in catalog.packages)
        wanted_on = sum(1 for item in packages if item["wantedOn"])
        return {
            "ok": True,
            "version": __version__,
            "gameRunning": is_game_running(),
            "profile": profile.to_dict(),
            "applied": self._applied(),
            "summary": {
                "packagesTotal": len(catalog.packages),
                "packagesWantedOn": wanted_on,
                "packagesSelected": selected_existing,
                "packagesStashed": sum(1 for item in packages if item["stashed"]),
                "modsTotal": len(catalog.mods),
                "modsOn": len(resolution.enabled),
                "modsOff": len(resolution.disabled),
                "problemErrors": len(resolution.errors),
                "problemWarnings": len(resolution.warnings),
                "toPause": len(stash_plan.pause),
                "toRestore": len(stash_plan.restore),
            },
            "problems": [_problem_dict(problem) for problem in resolution.problems],
            "notes": list(stash_plan.notes),
            "plan": {"pause": [package.key for package in stash_plan.pause], "restore": [package.key for package in stash_plan.restore]},
            "packages": packages,
        }

    def _bootstrap(self) -> dict:
        catalog = scan(self.paths)
        applied = self._applied()
        profiles = [
            {
                "slug": profile.slug,
                "title": profile.title,
                "description": profile.description,
                "base": profile.base,
                "packageCount": len(profile.packages),
                "extraMods": len(profile.extra_mods),
                "disabledMods": len(profile.disabled_mods),
            }
            for profile in self.store.list()
        ]
        slugs = [item["slug"] for item in profiles]
        applied_slug = applied.get("profile") if applied else None
        if applied_slug in slugs:
            active = applied_slug
        elif "all" in slugs:
            active = "all"
        else:
            active = slugs[0] if slugs else None
        return {
            "ok": True,
            "version": __version__,
            "gameRunning": is_game_running(),
            "applied": applied,
            "profiles": profiles,
            "activeProfile": active,
            "profileErrors": list(self.store.errors),
            "paths": {
                "mods": str(self.paths.user_mods_dir),
                "modio": str(self.paths.modio_mods_dir or ""),
                "log": str(self.paths.log_path),
                "data": str(self.paths.data_dir),
            },
            "stats": {
                "packages": len(catalog.packages),
                "mods": len(catalog.mods),
                "stashed": sum(1 for package in catalog.packages.values() if package.stashed),
                "scanErrors": len(catalog.errors),
                "duplicates": len(catalog.duplicates),
            },
        }

    # ------------------------------------------------------------------ publikt

    @_guard
    def bootstrap(self) -> dict:
        return self._bootstrap()

    @_guard
    def packages(self, slug: str) -> dict:
        """Paketlistan för en profil: status, plan, problem och undermods."""
        self.store.list()  # uppdaterar self.store.errors
        profile = self._load(slug)
        return self._state_payload(profile, scan(self.paths))

    @_guard
    def set_package(self, slug: str, key: str, on: bool) -> dict:
        """Slår på/av ett paket i profilen och sparar. Returnerar samma data som packages()."""
        profile = self._load(slug)
        catalog = scan(self.paths)
        if key not in catalog.packages:
            return {"ok": False, "error": "unknown-package", "message": f"Paketet '{key}' finns inte installerat."}
        on = bool(on)
        selected = key in profile.packages
        if profile.base == "none":
            if on and not selected:
                profile.packages.append(key)
            elif not on and selected:
                profile.packages.remove(key)
        else:
            if on and selected:
                profile.packages.remove(key)
            elif not on and not selected:
                profile.packages.append(key)
        self.store.save(profile)
        return self._state_payload(profile, catalog)

    @_guard
    def create_profile(self, title: str, clone_from: str | None = None) -> dict:
        """Skapar en ny profil, antingen tom (allt av) eller som en kopia av en befintlig."""
        title = (title or "").strip()
        if not title:
            return {"ok": False, "error": "title", "message": "Profilen måste ha en titel."}
        existing = {profile.slug for profile in self.store.list()}
        counter = 1
        while f"egen-{counter}" in existing:
            counter += 1
        slug = f"egen-{counter}"
        if clone_from:
            source = self._load(clone_from)
            profile = Profile(
                slug=slug,
                title=title,
                description=source.description,
                base=source.base,
                packages=list(source.packages),
                extra_mods=list(source.extra_mods),
                disabled_mods=list(source.disabled_mods),
            )
        else:
            profile = Profile(slug=slug, title=title, description="", base="none", packages=[])
        self.store.save(profile)
        result = self._bootstrap()
        result["created"] = slug
        return result

    @_guard
    def delete_profile(self, slug: str) -> dict:
        if not self.store.delete(slug):
            return {"ok": False, "error": "not-found", "message": f"Profilen '{slug}' finns inte."}
        current = self.state.load()
        applied = current.get("applied")
        if isinstance(applied, dict) and applied.get("profile") == slug:
            current["applied"] = None
            self.state.save(current)
        result = self._bootstrap()
        result["deleted"] = slug
        return result

    @_guard
    def apply_profile(self, slug: str, fix: bool = False, force: bool = False) -> dict:
        """Tillämpar profilen: pausar/återaktiverar paketmappar."""
        profile = self._load(slug)
        catalog = scan(self.paths)
        fix_changes: list[str] = []
        if fix:
            fix_changes = add_missing_dependencies(profile, catalog)
            if fix_changes:
                self.store.save(profile)
        resolution = resolve(profile, catalog)
        if resolution.errors and not force:
            return {
                "ok": False,
                "error": "profile-errors",
                "message": "Profilen har fel som måste åtgärdas först.",
                "problems": [_problem_dict(problem) for problem in resolution.problems],
                "fixChanges": fix_changes,
            }
        if is_game_running() and not force:
            return {"ok": False, "error": "game-running", "message": "Anno 1800 körs. Stäng spelet och försök igen."}
        stash_plan = plan_stash(profile, catalog, resolution)
        result = apply_plan(self.paths, catalog, stash_plan) if not stash_plan.empty else None
        paused_keys = [package.key for package in stash_plan.pause] if result is None else result.paused
        restored_keys = [package.key for package in stash_plan.restore] if result is None else result.restored
        stashed_before = {package.key for package in catalog.packages.values() if package.stashed}
        paused_now = sorted((stashed_before | set(paused_keys)) - set(restored_keys))
        titles = {package.key: package.title for package in catalog.packages.values()}
        current = self.state.load()
        current["applied"] = {
            "profile": profile.slug,
            "title": profile.title,
            "at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "mechanism": "stash",
            "paused": paused_now,
        }
        self.state.save(current)
        fresh_catalog = scan(self.paths)
        payload = self._state_payload(profile, fresh_catalog)
        payload.update(
            {
                "appliedNow": {
                    "paused": [{"key": key, "title": titles.get(key, key)} for key in paused_keys],
                    "restored": [{"key": key, "title": titles.get(key, key)} for key in restored_keys],
                    "moveProblems": list(result.problems) if result is not None else [],
                    "fixChanges": fix_changes,
                }
            }
        )
        return payload

    @_guard
    def reset_all(self, force: bool = False) -> dict:
        """Återaktiverar alla pausade paket."""
        if is_game_running() and not force:
            return {"ok": False, "error": "game-running", "message": "Anno 1800 körs. Stäng spelet och försök igen."}
        catalog = scan(self.paths)
        stashed = [package for package in catalog.sorted_packages() if package.stashed]
        titles = {package.key: package.title for package in stashed}
        result = restore_all(self.paths, catalog) if stashed else None
        current = self.state.load()
        current["applied"] = None
        self.state.save(current)
        payload = self._bootstrap()
        payload["resetNow"] = {
            "restored": [{"key": key, "title": titles.get(key, key)} for key in (result.restored if result else [])],
            "moveProblems": list(result.problems) if result else [],
        }
        return payload

    @_guard
    def verify_profile(self, slug: str) -> dict:
        """Jämför senaste modladdningen i loggen med profilen."""
        profile = self._load(slug)
        catalog = scan(self.paths)
        session = parse_log(self.paths.log_path)
        if session is None:
            return {"ok": False, "error": "no-log", "message": f"Ingen 'Load mods'-rad hittades i {self.paths.log_path}. Starta spelet en gång först."}
        resolution = resolve(profile, catalog)
        result = verify_session(session, resolution)
        return {
            "ok": True,
            "matches": result.ok,
            "profile": profile.slug,
            "profileTitle": profile.title,
            "sessionStarted": session.started,
            "complete": session.complete,
            "loadedCount": len(session.loaded),
            "expectedOn": len(resolution.enabled),
            "expectedOff": len(resolution.disabled),
            "missing": [{"id": mod_id, "name": _label(catalog, mod_id)} for mod_id in result.missing],
            "unexpected": [
                {"id": mod_id, "name": session.loaded[mod_id].name if mod_id in session.loaded else mod_id} for mod_id in result.unexpected
            ],
        }


def _label(catalog: Catalog, mod_id: str) -> str:
    mod = catalog.mods.get(mod_id)
    return mod.name if mod else mod_id
