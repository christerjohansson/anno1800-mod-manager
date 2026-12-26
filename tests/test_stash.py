"""Tester för pausmekanismen: flytta paket till mods_disabled och tillbaka."""

from __future__ import annotations

import unittest

from support import FakeAnnoTestCase, modinfo

from anno_mod_manager import stash
from anno_mod_manager.catalog import scan
from anno_mod_manager.models import MANUAL_PREFIX
from anno_mod_manager.profiles import Profile, add_missing_dependencies, resolve


class StashTestCase(FakeAnnoTestCase):
    def setUp(self) -> None:
        super().setUp()
        # Paket 1: kärnmod (kräver shared). Paket 2: delad (shared + extra). Paket 3: valfri. Manuell: own.
        self.add_modio_package(1, "Kärnmod", {"[A] A": modinfo("a", "A", ModDependencies=["shared"])})
        self.add_modio_package(2, "Delad", {"[S] Shared": modinfo("shared", "Shared"), "[E] Extra": modinfo("extra", "Extra")})
        self.add_modio_package(3, "Valfri", {"[V] V": modinfo("v", "V")})
        self.add_manual_mod("[Misc] Egen", modinfo("own", "Egen"))
        self.manual_key = MANUAL_PREFIX + "[Misc] Egen"

    def apply(self, profile: Profile):
        catalog = scan(self.paths)
        resolution = resolve(profile, catalog)
        plan = stash.plan(profile, catalog, resolution)
        result = stash.apply_plan(self.paths, catalog, plan)
        return plan, result


class StashPlanTests(StashTestCase):
    def test_base_none_pauses_everything_not_selected(self) -> None:
        profile = Profile(slug="p", title="P", base="none", packages=["1", "2"])
        catalog = scan(self.paths)
        plan = stash.plan(profile, catalog, resolve(profile, catalog))
        # Inget är pausat än, så 1 och 2 behöver inte återaktiveras – bara 3 och den manuella pausas.
        self.assertEqual(plan.restore, [])
        self.assertEqual({p.key for p in plan.pause}, {"3", self.manual_key})
        self.assertEqual(plan.notes, [])

    def test_base_all_pauses_only_excluded_packages(self) -> None:
        profile = Profile(slug="p", title="P", base="all", packages=["3"])
        catalog = scan(self.paths)
        plan = stash.plan(profile, catalog, resolve(profile, catalog))
        self.assertEqual([p.key for p in plan.pause], ["3"])
        self.assertEqual(plan.restore, [])

    def test_extra_mods_keeps_a_whole_package_on(self) -> None:
        # Pausning gäller hela paket: en mod i extraMods gör att hela paketet inte pausas.
        profile = Profile(slug="p", title="P", base="none", packages=["1"], extra_mods=["v"])
        catalog = scan(self.paths)
        resolution = resolve(profile, catalog)
        self.assertIn("v", resolution.enabled)
        plan = stash.plan(profile, catalog, resolution)
        self.assertNotIn("3", [p.key for p in plan.pause])
        self.assertIn(self.manual_key, [p.key for p in plan.pause])

    def test_disabled_mods_for_whole_package_pauses_it(self) -> None:
        profile = Profile(slug="p", title="P", base="all", disabled_mods=["v"])
        catalog = scan(self.paths)
        plan = stash.plan(profile, catalog, resolve(profile, catalog))
        self.assertEqual([p.key for p in plan.pause], ["3"])
        self.assertTrue(any("disabledMods" in note for note in plan.notes))

    def test_disabled_mods_for_one_mod_warns(self) -> None:
        profile = Profile(slug="p", title="P", base="all", disabled_mods=["extra"])
        catalog = scan(self.paths)
        plan = stash.plan(profile, catalog, resolve(profile, catalog))
        self.assertEqual(plan.pause, [])
        self.assertTrue(any("disabledMods kan inte tillämpas" in note for note in plan.notes))

    def test_nothing_to_do_when_already_stashed(self) -> None:
        profile = Profile(slug="p", title="P", base="all")
        self.apply(profile)  # allt redan på
        catalog = scan(self.paths)
        plan = stash.plan(profile, catalog, resolve(profile, catalog))
        self.assertTrue(plan.empty)


class StashApplyTests(StashTestCase):
    def test_apply_moves_packages_and_rescan_finds_them_stashed(self) -> None:
        profile = Profile(slug="p", title="P", base="none", packages=["1", "2"])
        plan, result = self.apply(profile)
        self.assertEqual(result.problems, [])
        self.assertEqual(sorted(result.paused), sorted(["3", self.manual_key]))
        self.assertEqual(result.restored, [])

        # Mapparna ligger nu i mods_disabled, inte i mods.
        self.assertTrue((self.modio_stash_dir_test / "3").is_dir())
        self.assertFalse((self.modio_mods / "3").exists())
        self.assertTrue((self.paths.manual_stash_dir / "[Misc] Egen").is_dir())
        self.assertFalse((self.user_mods / "[Misc] Egen").exists())

        catalog = scan(self.paths)
        self.assertTrue(catalog.packages["3"].stashed)
        self.assertTrue(catalog.packages[self.manual_key].stashed)
        self.assertFalse(catalog.packages["1"].stashed)
        self.assertEqual(catalog.warnings, [])
        # Alla mods finns fortfarande i katalogen.
        self.assertEqual(set(catalog.mods), {"a", "shared", "extra", "v", "own"})

    def test_switching_profile_restores_and_pauses(self) -> None:
        self.apply(Profile(slug="p", title="P", base="none", packages=["1", "2"]))
        # Ny profil: allt på utom paket 1. Då ska 3 och den manuella tillbaka och 1 pausas.
        profile = Profile(slug="q", title="Q", base="all", packages=["1"])
        plan, result = self.apply(profile)
        self.assertEqual(result.problems, [])
        self.assertEqual(result.paused, ["1"])
        self.assertEqual(sorted(result.restored), sorted(["3", self.manual_key]))
        catalog = scan(self.paths)
        self.assertEqual({p.key for p in catalog.packages.values() if p.stashed}, {"1"})
        self.assertTrue((self.modio_mods / "3").is_dir())
        self.assertFalse((self.modio_mods / "1").exists())

    def test_restore_all(self) -> None:
        self.apply(Profile(slug="p", title="P", base="none", packages=["1", "2"]))
        catalog = scan(self.paths)
        result = stash.restore_all(self.paths, catalog)
        self.assertEqual(sorted(result.restored), sorted(["3", self.manual_key]))
        self.assertEqual(result.problems, [])
        catalog = scan(self.paths)
        self.assertFalse(any(p.stashed for p in catalog.packages.values()))
        self.assertTrue((self.modio_mods / "3").is_dir())
        self.assertTrue((self.user_mods / "[Misc] Egen").is_dir())

    def test_collision_is_reported_and_nothing_is_lost(self) -> None:
        # En mapp med samma namn finns redan i mods_disabled -> hoppa över, rapportera.
        (self.modio_stash_dir_test / "3").mkdir(parents=True)
        plan, result = self.apply(Profile(slug="p", title="P", base="none", packages=["1", "2"]))
        self.assertEqual(result.paused, [self.manual_key])
        self.assertEqual(len(result.problems), 1)
        self.assertIn("finns redan", result.problems[0])
        self.assertTrue((self.modio_mods / "3").is_dir())

    def test_stash_roundtrip_with_manual_zip(self) -> None:
        self.add_manual_zip("ZipMod.zip", {"ZipMod/data": modinfo("zip_mod", "Zipmod")})
        self.apply(Profile(slug="p", title="P", base="none", packages=["1", "2", "3"]))
        catalog = scan(self.paths)
        zip_key = MANUAL_PREFIX + "ZipMod.zip"
        self.assertTrue(catalog.packages[zip_key].stashed)
        self.assertTrue((self.paths.manual_stash_dir / "ZipMod.zip").is_file())
        result = stash.restore_all(self.paths, catalog)
        self.assertIn(zip_key, result.restored)
        self.assertTrue((self.user_mods / "ZipMod.zip").is_file())

    def test_broken_package_without_mods_can_still_be_paused(self) -> None:
        broken = self.modio_mods / "9" / "[Trasig] Mod"
        broken.mkdir(parents=True)
        (broken / "modinfo.json").write_text('{"ModID": ', encoding="utf-8")
        state_path = self.modio_dir / "metadata" / "state.json"
        import json

        state = json.loads(state_path.read_text(encoding="utf-8"))
        state["Mods"].append({"ID": 9, "PathOnDisk": str(self.modio_mods / "9"), "Profile": {"name": "Trasig"}})
        state_path.write_text(json.dumps(state), encoding="utf-8")

        catalog = scan(self.paths)
        self.assertEqual(catalog.packages["9"].mod_ids, ())
        profile = Profile(slug="p", title="P", base="none", packages=["1", "2"])
        plan = stash.plan(profile, catalog, resolve(profile, catalog))
        self.assertIn("9", [p.key for p in plan.pause])

    def test_fix_dependencies_then_plan_has_no_pause_for_needed_package(self) -> None:
        # "1" kräver shared som bara finns i paket 2. Utan 2 blir det fel; --fix lägger shared i extraMods.
        profile = Profile(slug="p", title="P", base="none", packages=["1"])
        catalog = scan(self.paths)
        self.assertTrue(resolve(profile, catalog).errors)
        add_missing_dependencies(profile, catalog)
        catalog = scan(self.paths)
        resolution = resolve(profile, catalog)
        self.assertEqual(resolution.errors, [])
        # Paket 2 pausas ändå (shared laddas... nej: pausning gäller hela paket, så shared försvinner).
        # Därför ska planen inte pausa paket 2 när shared står i extraMods.
        plan = stash.plan(profile, catalog, resolution)
        self.assertNotIn("2", [p.key for p in plan.pause])

    @property
    def modio_stash_dir_test(self):
        return self.paths.modio_stash_dir


if __name__ == "__main__":
    unittest.main()
