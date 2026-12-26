"""Änd-till-änd-test av kommandoraden mot en låtsasinstallation."""

from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from support import FakeAnnoTestCase, modinfo

from anno_mod_manager import cli


class CliTestCase(FakeAnnoTestCase):
    def setUp(self) -> None:
        super().setUp()
        # Miniatyr av en riktig installation: kärnmod kräver shared-pools, valfri och tung är egna paket,
        # manual är en manuell mod.
        self.add_modio_package(1, "Kärnmod", {"[A] Kärnmod": modinfo("karn", "Kärnmod", ModDependencies=["shared-pools"])})
        self.add_modio_package(2, "Delad", {"[S] Shared Pools": modinfo("shared-pools", "Shared Pools")})
        self.add_modio_package(3, "Valfri", {"[V] Valfri mod": modinfo("valfri", "Valfri mod")})
        self.add_modio_package(4, "Tung", {"[T] Tung mod": modinfo("tung", "Tung mod")})
        self.add_modio_package(5, "Logga", {"[Misc] GoT Logo": modinfo("logo_mod", "GoT Logo")})
        self.add_manual_mod("[Misc] No Snow and Rain", modinfo("ChristerHQ_NoSnowAndRain", "No Snow and Rain"))

    def run_cli(self, *argv: str, game_running: bool = False) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(cli, "discover", side_effect=lambda data_dir=None: self.paths):
            with mock.patch.object(cli, "is_game_running", return_value=game_running):
                with redirect_stdout(out), redirect_stderr(err):
                    code = cli.main(["--data-dir", str(self.data_dir), *argv])
        return code, out.getvalue(), err.getvalue()

    def write_profile(self, **data: object) -> str:
        profile = {"format": 1, "slug": "egen", "title": "Egen", "base": "all", "packages": [], "extraMods": [], "disabledMods": []}
        profile.update(data)
        source = self.root / f"{profile['slug']}.json"
        source.write_text(json.dumps(profile), encoding="utf-8")
        self.run_cli("import", str(source), "--force")
        return str(profile["slug"])

    def test_scan_and_mods(self) -> None:
        code, out, _ = self.run_cli("scan", "--packages")
        self.assertEqual(code, 0)
        self.assertIn("Paket:  6", out)
        self.assertIn("Mods:   6", out)
        self.assertIn("pausade 0", out)
        self.assertIn("Kärnmod", out)

        code, out, _ = self.run_cli("mods", "--package", "1")
        self.assertEqual(code, 0)
        self.assertIn("karn", out)
        self.assertIn("shared-pools", out)

    def test_profiles_are_seeded_once(self) -> None:
        code, out, _ = self.run_cli("profiles")
        self.assertEqual(code, 0)
        for slug in ("core", "core-optional", "all", "vanilla"):
            self.assertIn(slug, out)
        profiles = sorted(p.name for p in (self.data_dir / "profiles").glob("*.json"))
        self.assertEqual(profiles, ["all.json", "core-optional.json", "core.json", "vanilla.json"])

    def test_apply_pauses_packages_and_verify_checks_the_log(self) -> None:
        slug = self.write_profile(slug="bara-karn", base="none", packages=["1", "2"])
        code, out, _ = self.run_cli("show", slug)
        self.assertEqual(code, 0)
        self.assertIn("Problem: inga", out)

        code, out, _ = self.run_cli("apply", slug, "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("Torrkörning", out)
        self.assertTrue((self.modio_mods / "3").is_dir())  # inget flyttat

        code, out, _ = self.run_cli("apply", slug)
        self.assertEqual(code, 0, out)
        # Paket 3, 4, 5 och den manuella moden är pausade; 1 och 2 är kvar i mods.
        self.assertTrue((self.modio_mods / "1").is_dir())
        self.assertTrue((self.modio_mods / "2").is_dir())
        for key in ("3", "4", "5"):
            self.assertFalse((self.modio_mods / key).exists())
            self.assertTrue((self.paths.modio_stash_dir / key).is_dir())
        self.assertTrue((self.paths.manual_stash_dir / "[Misc] No Snow and Rain").is_dir())
        self.assertFalse((self.user_mods / "[Misc] No Snow and Rain").exists())

        code, out, _ = self.run_cli("status")
        self.assertEqual(code, 0)
        self.assertIn("Pausade paket: 4 av 6", out)
        self.assertIn("Tillämpad profil: bara-karn", out)

        # Loggen saknar de pausade mods -> OK.
        self.write_log(
            "[2026-12-26 18:00:00.000] [info] Load mods\n"
            "[2026-12-26 18:00:01.000] [info] Load [A] Kärnmod (1.0, karn) from x\n"
            "[2026-12-26 18:00:01.100] [info] Load [S] Shared Pools (1.0, shared-pools) from x\n"
            "[2026-12-26 18:00:02.000] [info] Loading complete\n"
        )
        code, out, _ = self.run_cli("verify")
        self.assertEqual(code, 0, out)
        self.assertIn("OK", out)

        # En pausad mod som ändå laddas -> avvikelse.
        self.write_log(
            "[2026-12-26 18:00:00.000] [info] Load mods\n"
            "[2026-12-26 18:00:01.000] [info] Load [A] Kärnmod (1.0, karn) from x\n"
            "[2026-12-26 18:00:01.100] [info] Load [S] Shared Pools (1.0, shared-pools) from x\n"
            "[2026-12-26 18:00:01.200] [info] Load [V] Valfri mod (1.0, valfri) from x\n"
            "[2026-12-26 18:00:02.000] [info] Loading complete\n"
        )
        code, out, _ = self.run_cli("verify")
        self.assertEqual(code, 1)
        self.assertIn("AVVIKELSE", out)
        self.assertIn("valfri", out)

        code, out, _ = self.run_cli("reset")
        self.assertEqual(code, 0)
        for key in ("3", "4", "5"):
            self.assertTrue((self.modio_mods / key).is_dir())
        self.assertTrue((self.user_mods / "[Misc] No Snow and Rain").is_dir())
        self.assertFalse(self.paths.modio_stash_dir.exists() and any(self.paths.modio_stash_dir.iterdir()))
        code, out, _ = self.run_cli("status")
        self.assertIn("Pausade paket: 0 av 6", out)
        self.assertIn("Tillämpad profil: ingen", out)

    def test_switch_profile_moves_folders_both_ways(self) -> None:
        self.run_cli("profiles")
        self.run_cli("apply", "vanilla")  # allt pausas
        self.assertFalse((self.modio_mods / "1").exists())
        code, out, _ = self.run_cli("mods")
        self.assertIn("pausad", out)
        code, out, _ = self.run_cli("apply", "all")
        self.assertEqual(code, 0, out)
        self.assertTrue((self.modio_mods / "1").is_dir())
        self.assertTrue((self.user_mods / "[Misc] No Snow and Rain").is_dir())

    def test_apply_refuses_when_profile_has_errors_unless_fixed_or_forced(self) -> None:
        slug = self.write_profile(slug="trasig", base="none", packages=["1"])
        code, out, _ = self.run_cli("apply", slug)
        self.assertEqual(code, 2)
        self.assertIn("[FEL]", out)
        self.assertIn("kräver", out)
        self.assertTrue((self.modio_mods / "3").is_dir())

        code, out, _ = self.run_cli("apply", slug, "--fix")
        self.assertEqual(code, 0, out)
        self.assertIn("shared-pools", out)
        # shared-pools står nu i extraMods -> paket 2 (som innehåller den) pausas inte.
        self.assertTrue((self.modio_mods / "2").is_dir())
        self.assertTrue((self.modio_mods / "1").is_dir())

        saved = json.loads((self.data_dir / "profiles" / "trasig.json").read_text(encoding="utf-8"))
        self.assertIn("shared-pools", saved["extraMods"])

    def test_apply_refuses_when_game_is_running(self) -> None:
        self.run_cli("profiles")
        code, out, _ = self.run_cli("apply", "vanilla", game_running=True)
        self.assertEqual(code, 2)
        self.assertIn("verkar köra", out)
        self.assertTrue((self.modio_mods / "1").is_dir())

    def test_export_and_delete(self) -> None:
        self.run_cli("profiles")
        out_file = self.root / "export.json"
        code, out, _ = self.run_cli("export", "vanilla", "--output", str(out_file))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out_file.read_text(encoding="utf-8"))["slug"], "vanilla")
        code, out, _ = self.run_cli("delete", "vanilla")
        self.assertEqual(code, 0)
        code, out, _ = self.run_cli("delete", "vanilla")
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
