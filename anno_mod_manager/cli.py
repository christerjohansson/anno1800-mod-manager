"""Kommandoradsgränssnitt för Anno Mod Manager."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from . import __version__
from .builtin import default_profiles
from .catalog import Catalog, Package, scan
from .logscan import parse_log, verify_session
from .paths import AnnoPaths, discover
from .process import is_game_running
from .profiles import (
    Profile,
    ProfileError,
    ProfileStore,
    Resolution,
    add_missing_dependencies,
    resolve,
)
from .stash import apply_plan, package_wanted_on, plan as plan_stash, restore_all
from .state import StateStore


# --------------------------------------------------------------------------- hjälpare


def _setup_streams() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def _print_table(headers: list[str], rows: list[list[str]], right: frozenset[int] = frozenset()) -> None:
    widths = [len(h) for h in headers]
    for row in rows:
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], len(cell))

    def render(cells: list[str]) -> str:
        parts = [cell.rjust(widths[i]) if i in right else cell.ljust(widths[i]) for i, cell in enumerate(cells)]
        return "  ".join(parts).rstrip()

    print(render(headers))
    print("  ".join("-" * width for width in widths))
    for row in rows:
        print(render(row))


def _ensure_builtin(store: ProfileStore, state: StateStore) -> None:
    """Skapar standardprofilerna en gång, om inga profiler finns än."""
    current = state.load()
    if current.get("builtinsSeeded") and store.list():
        return
    for profile in default_profiles():
        if not store.exists(profile.slug):
            store.save(profile)
    current["builtinsSeeded"] = True
    state.save(current)


def _package_status(package: Package, profile: Profile | None, resolution: Resolution | None) -> str:
    """Paketets status: vad profilen vill och om mappen just nu är pausad.

    "på" / "på a/b"      – paketet ska vara påslaget (a/b = mods på av totalt)
    "på (pausad)"        – profilen vill ha paketet på, men mappen ligger i mods_disabled
    "delvis k/… (extraMods)" – paketet är avstängt men enskilda mods i det är påslagna
    "av" / "av (pausad)" – paketet ska vara avstängt
    Utan profil visas bara "pausad" för paket i mods_disabled.
    """
    if profile is None or resolution is None:
        return "pausad" if package.stashed else ""
    if package_wanted_on(profile, package, resolution):
        active = sum(1 for mod_id in package.mod_ids if mod_id in resolution.enabled)
        text = "på" if active == len(package.mod_ids) else f"på {active}/{len(package.mod_ids)}"
        return text + (" (pausad)" if package.stashed else "")
    return "av" + (" (pausad)" if package.stashed else "")


def _print_problems(resolution: Resolution, indent: str = "  ") -> None:
    for problem in resolution.problems:
        tag = "FEL" if problem.severity == "error" else "VARNING"
        print(f"{indent}[{tag}] {problem.message}")


def _print_packages(title: str, packages: list[Package], limit: int = 15) -> None:
    if not packages:
        return
    print(f"  {title}: {len(packages)}")
    for package in packages[:limit]:
        print(f"      - {package.title} ({package.key})")
    if len(packages) > limit:
        print(f"      ... och {len(packages) - limit} till")


def _applied(state: StateStore) -> dict | None:
    applied = state.load().get("applied")
    return applied if isinstance(applied, dict) else None


# --------------------------------------------------------------------------- kommandon


def cmd_scan(args: argparse.Namespace, paths: AnnoPaths, store: ProfileStore, state: StateStore) -> int:
    catalog = scan(paths)
    modio_count = sum(1 for p in catalog.packages.values() if p.source != "manual")
    manual_count = sum(1 for p in catalog.packages.values() if p.source == "manual")
    print("Anno 1800 – modinventering")
    print(f"  Manuella mods:  {paths.user_mods_dir}")
    print(f"  mod.io:         {paths.modio_mods_dir or '(hittades inte)'}")
    print(f"  Verktygets data: {paths.data_dir}")
    print()
    stashed_count = sum(1 for p in catalog.packages.values() if p.stashed)
    print(f"  Paket:  {len(catalog.packages)}  (mod.io {modio_count}, manuella {manual_count}; pausade {stashed_count})")
    print(f"  Mods:   {len(catalog.mods)} unika ModIDs")
    print(f"  Delade ModIDs: {len(catalog.duplicates)} finns i flera paket (laddaren laddar bara en kopia)")
    print(f"  Fel:    {len(catalog.errors)} modinfo.json gick inte att läsa")
    print(f"  Varningar: {len(catalog.warnings)}")
    if args.duplicates:
        for mod_id in catalog.duplicates:
            keys = ", ".join(catalog.providers[mod_id])
            print(f"    - {mod_id}: {keys}")
    for warning in catalog.warnings:
        print(f"    - {warning}")
    if catalog.errors:
        print("  Oläsbara modinfo.json:")
        for error in catalog.errors:
            print(f"    - {error.package_key}: {error.path} ({error.message})")
    if args.packages:
        print()
        rows = []
        for package in catalog.sorted_packages():
            source = "mod.io" if package.source != "manual" else "manuell"
            rows.append([package.key, source, str(len(package.mod_ids)), package.title])
        _print_table(["NYCKEL", "KÄLLA", "MODS", "TITEL"], rows, frozenset({2}))
    return 0


def cmd_mods(args: argparse.Namespace, paths: AnnoPaths, store: ProfileStore, state: StateStore) -> int:
    catalog = scan(paths)
    if args.package:
        package = catalog.packages.get(args.package)
        if package is None:
            print(f"Paketet '{args.package}' finns inte. Använd 'mods' för att se nycklarna.", file=sys.stderr)
            return 2
        print(f"{package.title}  [{package.key}]  {package.path}")
        if not package.mod_ids:
            print("  (inga läsbara mods i paketet)")
        rows = []
        for mod_id in package.mod_ids:
            mod = catalog.mods[mod_id]
            rows.append([mod.mod_id, mod.version or "–", ", ".join(mod.dependencies) or "–", mod.name])
        if rows:
            _print_table(["MODID", "VERSION", "KRÄVER", "NAMN"], rows)
        return 0

    profile: Profile | None = None
    resolution: Resolution | None = None
    if args.profile:
        profile = store.load(args.profile)
        resolution = resolve(profile, catalog)
        print(f"Profil: {profile.slug} – {profile.title}")

    rows = []
    for package in catalog.sorted_packages():
        source = "mod.io" if package.source != "manual" else "manuell"
        rows.append([package.key, source, _package_status(package, profile, resolution), str(len(package.mod_ids)), package.title])
    _print_table(["NYCKEL", "KÄLLA", "STATUS", "MODS", "TITEL"], rows, frozenset({3}))
    if resolution is not None:
        print(f"\nMods: {len(resolution.enabled)} på · {len(resolution.disabled)} av")
        print("Status: på = paketet ska vara påslaget · på a/b = paketet är på men en del av dess mods är avstängda")
        print("        av = paketet ska vara avstängt · (pausad) = mappen ligger i mods_disabled just nu")
    else:
        print("\nStatus: pausad = mappen ligger i mods_disabled och laddas inte")
    return 0


def cmd_profiles(args: argparse.Namespace, paths: AnnoPaths, store: ProfileStore, state: StateStore) -> int:
    _ensure_builtin(store, state)
    profiles = store.list()
    for error in store.errors:
        print(f"VARNING: kunde inte läsa profil: {error}")
    if not profiles:
        print("Inga profiler finns.")
        return 0
    applied = _applied(state)
    applied_slug = applied.get("profile") if applied else None
    rows = []
    for profile in profiles:
        base = "bara listade" if profile.base == "none" else "allt utom listade"
        description = profile.description if len(profile.description) <= 70 else profile.description[:67] + "..."
        marker = "*" if profile.slug == applied_slug else ""
        rows.append([profile.slug + marker, profile.title, base, str(len(profile.packages)), description])
    _print_table(["SLUG", "TITEL", "BAS", "PAKET", "BESKRIVNING"], rows, frozenset({3}))
    if applied_slug:
        print("\n* = senast tillämpad profil")
    return 0


def cmd_show(args: argparse.Namespace, paths: AnnoPaths, store: ProfileStore, state: StateStore) -> int:
    _ensure_builtin(store, state)
    profile = store.load(args.slug)
    catalog = scan(paths)
    resolution = resolve(profile, catalog)
    print(f"{profile.slug} – {profile.title}")
    if profile.description:
        print(f"  {profile.description}")
    base_text = "none (bara listade paket och mods är på)" if profile.base == "none" else "all (allt är på utom listade paket och mods)"
    selected_count = sum(1 for key in profile.packages if key in catalog.packages)
    total_packages = len(catalog.packages)
    if profile.base == "none":
        packages_text = f"{selected_count} påslagna av {total_packages}"
    else:
        packages_text = f"{total_packages - selected_count} påslagna av {total_packages} ({selected_count} avstängda)"
    print(f"  Bas: {base_text}")
    print(f"  Paket: {packages_text}")
    print(f"  Mods: {len(resolution.enabled)} på · {len(resolution.disabled)} av (totalt {len(catalog.mods)})")
    if profile.base == "none" or profile.disabled_mods:
        shared_on = sum(1 for m in resolution.enabled if len(catalog.providers.get(m, ())) > 1)
        if shared_on:
            print(f"  (varav {shared_on} är delade ModIDs som flera paket buntar in – de räknas bara en gång)")
    if profile.extra_mods:
        print(f"  extraMods: {', '.join(profile.extra_mods)}")
    if profile.disabled_mods:
        print(f"  disabledMods: {', '.join(profile.disabled_mods)}")
    if resolution.problems:
        print(f"  Problem ({len(resolution.errors)} fel, {len(resolution.warnings)} varningar):")
        _print_problems(resolution, indent="    ")
    else:
        print("  Problem: inga")
    if args.packages:
        rows = []
        for package in catalog.sorted_packages():
            status = _package_status(package, profile, resolution)
            if status.startswith("på") or status.startswith("delvis"):
                rows.append([package.key, status, package.title])
        print()
        _print_table(["NYCKEL", "STATUS", "TITEL"], rows)
    return 0


def cmd_apply(args: argparse.Namespace, paths: AnnoPaths, store: ProfileStore, state: StateStore) -> int:
    _ensure_builtin(store, state)
    profile = store.load(args.slug)
    catalog = scan(paths)

    if args.fix:
        changes = add_missing_dependencies(profile, catalog)
        if changes:
            store.save(profile)
            print("Beroenden kompletterade i profilen:")
            for change in changes:
                print(f"  - {change}")
            print()

    resolution = resolve(profile, catalog)
    print(f"Profil: {profile.slug} – {profile.title}")
    print(f"  Mods: {len(resolution.enabled)} på · {len(resolution.disabled)} av (totalt {len(catalog.mods)})")
    if resolution.problems:
        print(f"  Problem ({len(resolution.errors)} fel, {len(resolution.warnings)} varningar):")
        _print_problems(resolution, indent="    ")
    if resolution.errors and not args.force:
        print("\nAvbryter: åtgärda felen ovan, kör med --fix för att komplettera beroenden, eller --force för att tillämpa ändå.")
        return 2

    stash_plan = plan_stash(profile, catalog, resolution)
    paused_mods = sum(len(package.mod_ids) for package in stash_plan.pause)
    restored_mods = sum(len(package.mod_ids) for package in stash_plan.restore)
    print("\n  Ändringar mot hur mapparna ligger nu:")
    print(f"    Pausas (flyttas till mods_disabled): {len(stash_plan.pause)} paket · {paused_mods} mods")
    _print_packages("Pausas", stash_plan.pause)
    print(f"    Återaktiveras (flyttas tillbaka till mods): {len(stash_plan.restore)} paket · {restored_mods} mods")
    _print_packages("Återaktiveras", stash_plan.restore)
    if stash_plan.notes:
        print("  Observera:")
        for note in stash_plan.notes:
            print(f"    - {note}")

    if args.dry_run:
        print("\nTorrkörning: inga mappar flyttades.")
        return 0

    if is_game_running() and not args.force:
        print("\nAvbryter: Anno 1800 verkar köra. Stäng spelet och försök igen.")
        return 2

    if stash_plan.empty:
        print("\nInget att flytta – mapparna matchar redan profilen.")
    else:
        result = apply_plan(paths, catalog, stash_plan)
        for problem in result.problems:
            print(f"  [VARNING] {problem}")
        print(f"\n  Pausade: {len(result.paused)} paket · Återaktiverade: {len(result.restored)} paket")
        if result.problems and not result.paused and not result.restored:
            print("\nKunde inte flytta något – se varningarna ovan.")
            return 1

    current = state.load()
    paused_now = sorted(package.key for package in scan(paths).packages.values() if package.stashed)
    current["applied"] = {
        "profile": profile.slug,
        "title": profile.title,
        "at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "mechanism": "stash",
        "paused": paused_now,
    }
    state.save(current)

    print("\nKlart. Starta Anno 1800 – ändringen gäller från nästa uppstart.")
    print("Kontrollera efteråt med:  anno-mod verify")
    return 0


def cmd_reset(args: argparse.Namespace, paths: AnnoPaths, store: ProfileStore, state: StateStore) -> int:
    catalog = scan(paths)
    stashed = [package for package in catalog.sorted_packages() if package.stashed]
    current = state.load()
    if not stashed:
        current["applied"] = None
        state.save(current)
        print("Inga pausade paket – alla mods är redan påslagna.")
        return 0
    if is_game_running() and not args.force:
        print("Avbryter: Anno 1800 verkar köra. Stäng spelet och försök igen.")
        return 2
    result = restore_all(paths, catalog)
    for problem in result.problems:
        print(f"  [VARNING] {problem}")
    print(f"Återaktiverade {len(result.restored)} pausade paket – alla mods laddas som vanligt igen vid nästa uppstart.")
    if result.problems and not result.restored:
        return 1
    current["applied"] = None
    state.save(current)
    return 0


def cmd_status(args: argparse.Namespace, paths: AnnoPaths, store: ProfileStore, state: StateStore) -> int:
    catalog = scan(paths)
    stashed = [package for package in catalog.sorted_packages() if package.stashed]
    print(f"Anno 1800 körs just nu: {'ja' if is_game_running() else 'nej'}")
    print(f"Pausade paket: {len(stashed)} av {len(catalog.packages)} (mappar i mods_disabled)")
    for package in stashed[:10]:
        print(f"  - {package.title} ({package.key})")
    if len(stashed) > 10:
        print(f"  ... och {len(stashed) - 10} till")
    applied = _applied(state)
    if applied:
        print(f"Tillämpad profil: {applied.get('profile')} ({applied.get('title')}) sedan {applied.get('at')}")
    else:
        print("Tillämpad profil: ingen")
    session = parse_log(paths.log_path)
    if session is None:
        print(f"Logg: {paths.log_path} (ingen 'Load mods'-rad hittades)")
    else:
        state_text = "slutförd" if session.complete else "pågår/avbruten"
        print(f"Logg: senaste laddningen startade {session.started} ({state_text}, {len(session.loaded)} mods laddade)")
    return 0


def cmd_verify(args: argparse.Namespace, paths: AnnoPaths, store: ProfileStore, state: StateStore) -> int:
    _ensure_builtin(store, state)
    slug = args.profile
    if not slug:
        applied = _applied(state)
        slug = applied.get("profile") if applied else None
    if not slug:
        print("Ingen profil är tillämpad. Ange en med:  anno-mod verify --profile SLUG", file=sys.stderr)
        return 2
    profile = store.load(slug)
    catalog = scan(paths)
    session = parse_log(paths.log_path)
    if session is None:
        print(f"Ingen 'Load mods'-rad hittades i {paths.log_path}. Starta spelet en gång först.", file=sys.stderr)
        return 2
    resolution = resolve(profile, catalog)
    result = verify_session(session, resolution)
    state_text = "slutförd" if session.complete else "inte slutförd"
    print(f"Senaste modladdningen: startade {session.started} ({state_text}, {len(session.loaded)} mods laddade)")
    print(f"Profil: {profile.slug} – {profile.title}")
    print(f"  Förväntat: {len(resolution.enabled)} på · {len(resolution.disabled)} av")
    print(f"  Saknas (på i profilen men inte laddade): {len(result.missing)}")
    for mod_id in result.missing[:15]:
        print(f"      - {_mod_label(catalog, mod_id)}")
    if len(result.missing) > 15:
        print(f"      ... och {len(result.missing) - 15} till")
    print(f"  Oväntat laddade (av i profilen men ändå laddade): {len(result.unexpected)}")
    for mod_id in result.unexpected[:15]:
        logged = session.loaded.get(mod_id)
        print(f"      - {logged.name} ({mod_id})" if logged else f"      - {mod_id}")
    if len(result.unexpected) > 15:
        print(f"      ... och {len(result.unexpected) - 15} till")
    if not session.complete:
        print("  Loggen saknar 'Loading complete' – sessionen kan ha avbrutits innan laddningen blev klar.")
    if result.ok:
        print("  Resultat: OK – loggen stämmer med profilen.")
        return 0
    print("  Resultat: AVVIKELSE – se listorna ovan.")
    return 1


def _mod_label(catalog: Catalog, mod_id: str) -> str:
    mod = catalog.mods.get(mod_id)
    return f"{mod.name} ({mod_id})" if mod else mod_id


def cmd_delete(args: argparse.Namespace, paths: AnnoPaths, store: ProfileStore, state: StateStore) -> int:
    slug = args.slug
    if not store.delete(slug):
        print(f"Profilen '{slug}' finns inte.", file=sys.stderr)
        return 2
    print(f"Profilen '{slug}' är borttagen.")
    applied = _applied(state)
    if applied and applied.get("profile") == slug:
        print("Obs: profilen var tillämpad. Pausade paket är oförändrade – tillämpa en annan profil eller kör 'anno-mod reset'.")
    return 0


def cmd_export(args: argparse.Namespace, paths: AnnoPaths, store: ProfileStore, state: StateStore) -> int:
    profile = store.load(args.slug)
    text = json.dumps(profile.to_dict(), ensure_ascii=False, indent=2) + "\n"
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"Profilen '{profile.slug}' exporterad till {args.output}.")
    else:
        sys.stdout.write(text)
    return 0


def cmd_import(args: argparse.Namespace, paths: AnnoPaths, store: ProfileStore, state: StateStore) -> int:
    source = Path(args.file)
    try:
        data = json.loads(source.read_text(encoding="utf-8-sig"))
        profile = Profile.from_dict(data)
    except (OSError, json.JSONDecodeError, ProfileError) as exc:
        print(f"Fel: kunde inte läsa profilen: {exc}", file=sys.stderr)
        return 2
    if store.exists(profile.slug) and not args.force:
        print(f"Det finns redan en profil med namnet '{profile.slug}'. Använd --force för att skriva över.", file=sys.stderr)
        return 2
    path = store.save(profile)
    print(f"Profilen '{profile.slug}' sparad som {path}.")
    return 0


# --------------------------------------------------------------------------- parser


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="anno-mod",
        description="Anno Mod Manager – byt mellan modprofiler för Anno 1800 utan att starta spelet.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--data-dir", metavar="MAPPE", help="Egen mapp för profiler och state (standard: user_data\\)")
    sub = parser.add_subparsers(dest="command", metavar="kommando", required=True)

    p = sub.add_parser("scan", help="Inventera installerade mods")
    p.add_argument("--packages", action="store_true", help="Visa alla paket med nyckel och titel")
    p.add_argument("--duplicates", action="store_true", help="Visa ModIDs som finns i flera paket")
    p.set_defaults(func=cmd_scan)

    p = sub.add_parser("mods", help="Lista paket (eller modsen i ett paket)")
    p.add_argument("--profile", metavar="SLUG", help="Visa på/av enligt profilen")
    p.add_argument("--package", metavar="NYCKEL", help="Visa modsen i ett paket, t.ex. 3227009 eller 'manual:...'")
    p.set_defaults(func=cmd_mods)

    p = sub.add_parser("profiles", help="Lista profiler (* = senast tillämpad)")
    p.set_defaults(func=cmd_profiles)

    p = sub.add_parser("show", help="Visa en profil med kontroll av beroenden och konflikter")
    p.add_argument("slug", metavar="SLUG")
    p.add_argument("--packages", action="store_true", help="Lista paketen som är på")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("apply", help="Tillämpa en profil (pausar/återaktiverar paket via mods_disabled)")
    p.add_argument("slug", metavar="SLUG")
    p.add_argument("--dry-run", action="store_true", help="Visa bara vad som skulle hända")
    p.add_argument("--fix", action="store_true", help="Slå på saknade beroenden i profilen först")
    p.add_argument("--force", action="store_true", help="Tillämpa även om fel finns eller spelet körs")
    p.set_defaults(func=cmd_apply)

    p = sub.add_parser("reset", help="Återaktivera alla pausade paket (tömmer mods_disabled)")
    p.add_argument("--force", action="store_true", help="Kör även om spelet verkar köra")
    p.set_defaults(func=cmd_reset)

    p = sub.add_parser("status", help="Visa läget: pausade paket, tillämpad profil, logg")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("verify", help="Jämför senaste modladdningen i loggen med profilen")
    p.add_argument("--profile", metavar="SLUG", help="Profil att kontrollera (standard: senast tillämpade)")
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser("delete", help="Ta bort en profil")
    p.add_argument("slug", metavar="SLUG")
    p.set_defaults(func=cmd_delete)

    p = sub.add_parser("export", help="Exportera en profil som JSON")
    p.add_argument("slug", metavar="SLUG")
    p.add_argument("--output", "-o", metavar="FIL", help="Skriv till fil i stället för stdout")
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("import", help="Importera en profil från JSON")
    p.add_argument("file", metavar="FIL")
    p.add_argument("--force", action="store_true", help="Skriv över en befintlig profil med samma slug")
    p.set_defaults(func=cmd_import)

    return parser


def main(argv: list[str] | None = None) -> int:
    _setup_streams()
    parser = build_parser()
    args = parser.parse_args(argv)
    paths = discover(data_dir=Path(args.data_dir) if args.data_dir else None)
    store = ProfileStore(paths.profiles_dir)
    state = StateStore(paths.state_path)
    try:
        return int(args.func(args, paths, store, state))
    except ProfileError as exc:
        print(f"Fel: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nAvbrutet.", file=sys.stderr)
        return 130
