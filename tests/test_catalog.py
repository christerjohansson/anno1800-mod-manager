"""Tester för inventeringen av mod.io-paket och manuella mods."""

from __future__ import annotations

import json
import unittest

from support import FakeAnnoTestCase, modinfo, write_modinfo

from anno_mod_manager.catalog import scan
from anno_mod_manager.models import MANUAL_PREFIX


class CatalogTests(FakeAnnoTestCase):
    def test_scans_modio_package_with_several_mods(self) -> None:
        self.add_modio_package(
            100,
            "Industrial Cities &amp; More",
            {
                "[Addon] Industrial Cities (Jakob)": modinfo("ow-cheese-jakob", "OW Cheese (Jakob)", ModDependencies=["shared-pools"]),
                "[Addon] Industrial Cities (Jakob)/ow-flax-jakob": modinfo("ow-flax-jakob", "OW Flax (Jakob)"),
            },
        )
        catalog = scan(self.paths)
        self.assertEqual(set(catalog.packages), {"100"})
        package = catalog.packages["100"]
        self.assertEqual(package.title, "Industrial Cities & More")
        self.assertEqual(set(package.mod_ids), {"ow-cheese-jakob", "ow-flax-jakob"})
        self.assertEqual(catalog.mods["ow-cheese-jakob"].dependencies, ("shared-pools",))
        self.assertEqual(catalog.package_of("ow-flax-jakob").key, "100")

    def test_broken_modinfo_is_reported_not_fatal(self) -> None:
        folder = self.modio_mods / "200" / "[Broken] Mod"
        folder.mkdir(parents=True)
        write_modinfo(folder, '{"ModID": "broken",')
        write_modinfo(self.modio_mods / "200" / "[OK] Mod", modinfo("fine", "Fine"))
        state = {"Mods": [{"ID": 200, "PathOnDisk": str(self.modio_mods / "200"), "Profile": {"name": "Broken Package"}}]}
        (self.modio_dir / "metadata" / "state.json").write_text(json.dumps(state), encoding="utf-8")

        catalog = scan(self.paths)
        self.assertIn("fine", catalog.mods)
        self.assertEqual(len(catalog.errors), 1)
        self.assertEqual(catalog.errors[0].package_key, "200")
        self.assertEqual(catalog.packages["200"].mod_ids, ("fine",))

    def test_cp1252_modinfo_is_read(self) -> None:
        raw = '{"ModID": "enc", "ModName": {"English": "Pris 5 £"}}'.encode("cp1252")
        self.add_modio_package(300, "Enc", {"[Misc] Enc": raw})
        catalog = scan(self.paths)
        self.assertEqual(catalog.mods["enc"].name, "Pris 5 £")

    def test_package_registered_but_missing_on_disk(self) -> None:
        state = {"Mods": [{"ID": 400, "PathOnDisk": str(self.modio_mods / "400"), "Profile": {"name": "Borta"}}]}
        (self.modio_dir / "metadata" / "state.json").write_text(json.dumps(state), encoding="utf-8")
        catalog = scan(self.paths)
        self.assertNotIn("400", catalog.packages)
        self.assertTrue(any("saknas" in w for w in catalog.warnings))

    def test_folder_not_in_state_is_still_read(self) -> None:
        write_modinfo(self.modio_mods / "500" / "[Misc] Ny", modinfo("ny", "Ny"))
        (self.modio_dir / "metadata" / "state.json").write_text(json.dumps({"Mods": []}), encoding="utf-8")
        catalog = scan(self.paths)
        self.assertIn("500", catalog.packages)
        self.assertIn("ny", catalog.mods)

    def test_manual_folder_and_zip(self) -> None:
        self.add_manual_mod("[Misc] No Snow and Rain", modinfo("ChristerHQ_NoSnowAndRain", "No Snow and Rain"))
        self.add_manual_zip("ZipMod.zip", {"ZipMod/data": modinfo("zip_mod", "Zipmod")})
        catalog = scan(self.paths)
        key = MANUAL_PREFIX + "[Misc] No Snow and Rain"
        self.assertEqual(catalog.packages[key].source, "manual")
        self.assertIn("ChristerHQ_NoSnowAndRain", catalog.mods)
        zip_key = MANUAL_PREFIX + "ZipMod.zip"
        self.assertEqual(catalog.packages[zip_key].source, "manual")
        self.assertEqual(catalog.mods["zip_mod"].path.name, "ZipMod.zip")

    def test_manual_folder_with_dash_is_skipped(self) -> None:
        self.add_manual_mod("-[Misc] Avstängd", modinfo("dash_mod", "Avstängd"))
        catalog = scan(self.paths)
        self.assertNotIn("dash_mod", catalog.mods)
        self.assertTrue(any("inledande '-'" in w for w in catalog.warnings))

    def test_activations_json_is_not_treated_as_mod(self) -> None:
        (self.user_mods / "activations.json").write_text('{"disabledIds": ["x"]}', encoding="utf-8")
        catalog = scan(self.paths)
        self.assertEqual(catalog.packages, {})
        self.assertEqual(catalog.warnings, [])

    def test_duplicate_mod_id_is_provided_by_both_packages(self) -> None:
        self.add_modio_package(600, "Ett", {"[A] A": modinfo("same", "Från mod.io")})
        self.add_manual_mod("[B] B", modinfo("same", "Från manuell"))
        catalog = scan(self.paths)
        manual_key = MANUAL_PREFIX + "[B] B"
        self.assertEqual(catalog.mods["same"].name, "Från mod.io")
        self.assertEqual(catalog.providers["same"], ("600", manual_key))
        self.assertEqual(catalog.duplicates, ["same"])
        self.assertEqual(catalog.packages["600"].mod_ids, ("same",))
        self.assertEqual(catalog.packages[manual_key].mod_ids, ("same",))
        self.assertEqual(catalog.warnings, [])

    def test_same_mod_twice_in_one_package_is_listed_once(self) -> None:
        self.add_modio_package(
            610,
            "Dubbel",
            {"[A] A": modinfo("samma", "A"), "[A] A/sub": modinfo("samma", "A igen")},
        )
        catalog = scan(self.paths)
        self.assertEqual(catalog.packages["610"].mod_ids, ("samma",))
        self.assertEqual(catalog.providers["samma"], ("610",))

    def test_game_install_mods_dir_is_scanned(self) -> None:
        from dataclasses import replace

        game_dir = self.root / "Game" / "Anno 1800"
        write_modinfo(game_dir / "mods" / "[X] Spelmod", modinfo("game_mod", "Spelmod"))
        catalog = scan(replace(self.paths, game_dir=game_dir))
        self.assertIn("game_mod", catalog.mods)
        self.assertEqual(catalog.packages[MANUAL_PREFIX + "[X] Spelmod"].path, game_dir / "mods" / "[X] Spelmod")

    def test_stashed_modio_package_is_found_in_mods_disabled(self) -> None:
        self.add_modio_package(800, "Pausad", {"[P] P": modinfo("pausad_mod", "Pausad")})
        stash = self.paths.modio_stash_dir
        stash.mkdir(parents=True)
        (self.modio_mods / "800").rename(stash / "800")
        catalog = scan(self.paths)
        package = catalog.packages["800"]
        self.assertTrue(package.stashed)
        self.assertEqual(package.path, stash / "800")
        self.assertIn("pausad_mod", catalog.mods)
        self.assertEqual(catalog.warnings, [])

    def test_stashed_manual_folder_and_zip(self) -> None:
        self.add_manual_mod("[Misc] Pausad", modinfo("pausad_manuell", "Pausad manuell"))
        self.add_manual_zip("PausadZip.zip", {"P/data": modinfo("pausad_zip", "Pausad zip")})
        stash = self.paths.manual_stash_dir
        stash.mkdir(parents=True)
        (self.user_mods / "[Misc] Pausad").rename(stash / "[Misc] Pausad")
        (self.user_mods / "PausadZip.zip").rename(stash / "PausadZip.zip")
        catalog = scan(self.paths)
        self.assertTrue(catalog.packages[MANUAL_PREFIX + "[Misc] Pausad"].stashed)
        self.assertTrue(catalog.packages[MANUAL_PREFIX + "PausadZip.zip"].stashed)
        self.assertEqual(set(catalog.mods), {"pausad_manuell", "pausad_zip"})

    def test_copy_in_both_mods_and_stash_warns_and_prefers_live(self) -> None:
        self.add_modio_package(810, "Dubblett", {"[D] D": modinfo("dubbel", "Dubbel")})
        stash = self.paths.modio_stash_dir
        stash.mkdir(parents=True)
        write_modinfo(stash / "810" / "[D] D", modinfo("dubbel", "Dubbel"))
        catalog = scan(self.paths)
        self.assertFalse(catalog.packages["810"].stashed)
        self.assertTrue(any("både mods och mods_disabled" in w for w in catalog.warnings))

    def test_dependents_of(self) -> None:
        self.add_modio_package(
            700,
            "Paket",
            {"[A] A": modinfo("a", "A", ModDependencies=["b"]), "[B] B": modinfo("b", "B")},
        )
        catalog = scan(self.paths)
        self.assertEqual([m.mod_id for m in catalog.dependents_of("b")], ["a"])
        self.assertEqual(catalog.dependents_of("a"), [])


if __name__ == "__main__":
    unittest.main()
