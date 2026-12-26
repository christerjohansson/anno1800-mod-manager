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
        # Samma struktur som de riktiga standardprofilerna förväntar sig, fast i miniatyr.
        self.add_modio_package(
            1,
            "Kärnmod",
            {"[A] Kärnmod": modinfo("karn", "Kärnmod", ModDependencies=["shared-pools"])},
        )
        self.add_modio_package(2, "Delad", {"[S] Shared Pools": modinfo("shared-pools", "Shared Pools")})
        self.add_modio_package(3, "Valfri", {"[V] Valfri mod": modinfo("valfri", "Valfri mod")})
        self.add_modio_package(4, "Tung", {"[T] Tung mod": modinfo("tung", "Tung mod")})
        self.add_modio_package(5, "Logga", {"[Misc] GoT Logo": modinfo("logo_mod", "GoT Logo")})
        self.add_manual_mod("[Misc] No Snow and Rain", modinfo("ChristerHQ_NoSnowAndRain", "No Snow and Rain"))
        self.log_text = (
            "[2026-12-26 18:00:00.000] [info] Load mods\n"
            "[2026-12-26 18:00:01.000] [info] Load [A] Kärnmod (1.0, karn) from x\n"
            "[2026-12-26 18:00:01.100] [info] Load [Misc] GoT Logo (1.0, logo_mod) from x\n"
            "[2026-12-26 18:00:02.000] [info] Loading complete\n"
        )

    def run_cli(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(cli, "discover", side_effect=lambda data_dir=None: self.paths):
            with mock.patch.object(cli, "is_game_running", return_value=False):
                with redirect_stdout(out), redirect_stderr(err):
                    code = cli.main(["--data-dir", str(self.data_dir), *argv])
        return code, out.getvalue(), err.getvalue()

    def test_scan_and_mods(self) -> None:
        code, out, _ = self.run_cli("scan", "--packages")
        self.assertEqual(code, 0)
        self.assertIn("Paket:  6", out)
        self.assertIn("Mods:   6", out)
        self.assertIn("Kärnmod", out)

        code, out, _ = self.run_cli("mods", "--package", "1")
        self.assertEqual(code, 0)
        self.assertIn("karn", out)

    def test_profiles_are_seeded_once(self) -> None:
        code, out, _ = self.run_cli("profiles")
        self.assertEqual(code, 0)
        for slug in ("core", "core-optional", "all", "vanilla"):
            self.assertIn(slug, out)
        profiles = sorted(p.name for p in (self.data_dir / "profiles").glob("*.json"))
        self.assertEqual(profiles, ["all.json", "core-optional.json", "core.json", "vanilla.json"])

    def test_custom_profile_roundtrip(self) -> None:
        custom = {
            "format": 1,
            "slug": "test-2disabled",
            "title": "Test: 2 avstängda",
            "description": "Alla på utom loggan och Kärnmod.",
            "base": "all",
            "packages": [],
            "extraMods": [],
            "disabledMods": ["logo_mod", "karn"],
        }
        source = self.root / "test.json"
        source.write_text(json.dumps(custom), encoding="utf-8")
        code, out, _ = self.run_cli("import", str(source))
        self.assertEqual(code, 0, out)

        code, out, _ = self.run_cli("show", "test-2disabled")
        self.assertEqual(code, 0)
        self.assertIn("Problem: inga", out)

        code, out, _ = self.run_cli("apply", "test-2disabled", "--dry-run")
        self.assertEqual(code, 0)
        self.assertFalse((self.user_mods / "activations.json").exists())
        self.assertIn("Torrkörning", out)

        code, out, _ = self.run_cli("apply", "test-2disabled")
        self.assertEqual(code, 0, out)
        path = self.user_mods / "activations.json"
        self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["disabledIds"], ["karn", "logo_mod"])

        # Loggen saknar övriga mods -> verify ska rapportera avvikelse.
        self.write_log(self.log_text)
        code, out, _ = self.run_cli("verify")
        self.assertEqual(code, 1)
        self.assertIn("AVVIKELSE", out)
        self.assertIn("karn", out)

        # En fullständig logg ger OK.
        full_log = "[2026-12-26 18:00:00.000] [info] Load mods\n"
        for mod_id in ("shared-pools", "valfri", "tung", "ChristerHQ_NoSnowAndRain"):
            full_log += f"[2026-12-26 18:00:01.000] [info] Load X (1.0, {mod_id}) from x\n"
        full_log += "[2026-12-26 18:00:02.000] [info] Loading complete\n"
        self.write_log(full_log)
        code, out, _ = self.run_cli("verify")
        self.assertEqual(code, 0, out)
        self.assertIn("OK", out)

        code, out, _ = self.run_cli("reset")
        self.assertEqual(code, 0)
        self.assertFalse(path.exists())
        code, out, _ = self.run_cli("status")
        self.assertEqual(code, 0)
        self.assertIn("Tillämpad profil: ingen", out)

    def test_apply_refuses_when_profile_has_errors_unless_forced(self) -> None:
        profile = {
            "format": 1,
            "slug": "trasig",
            "title": "Trasig",
            "base": "none",
            "packages": ["1"],
            "extraMods": [],
            "disabledMods": [],
        }
        source = self.root / "trasig.json"
        source.write_text(json.dumps(profile), encoding="utf-8")
        self.run_cli("import", str(source))
        code, out, _ = self.run_cli("apply", "trasig")
        self.assertEqual(code, 2)
        self.assertIn("[FEL]", out)
        self.assertIn("kräver", out)
        self.assertFalse((self.user_mods / "activations.json").exists())

        code, out, _ = self.run_cli("apply", "trasig", "--fix")
        self.assertEqual(code, 0, out)
        self.assertIn("shared-pools", out)

    def test_apply_refuses_when_game_is_running(self) -> None:
        self.run_cli("profiles")
        with mock.patch.object(cli, "discover", side_effect=lambda data_dir=None: self.paths):
            with mock.patch.object(cli, "is_game_running", return_value=True):
                out = io.StringIO()
                with redirect_stdout(out):
                    code = cli.main(["--data-dir", str(self.data_dir), "apply", "all"])
        self.assertEqual(code, 2)
        self.assertIn("verkar köra", out.getvalue())
        self.assertFalse((self.user_mods / "activations.json").exists())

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
