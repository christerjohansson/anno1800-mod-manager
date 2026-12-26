"""Tester för API-lagret som webbgränssnittet anropar."""

from __future__ import annotations

import json
import unittest
from unittest import mock

from support import FakeAnnoTestCase, modinfo

from anno_mod_manager.api import Api


class ApiTestCase(FakeAnnoTestCase):
    def setUp(self) -> None:
        super().setUp()
        # Kärnmod kräver shared-pools (finns i paket 2). Paket 3 och 4 är egna. Manual är manuell.
        self.add_modio_package(1, "Kärnmod", {"[A] Kärnmod": modinfo("karn", "Kärnmod", ModDependencies=["shared-pools"])})
        self.add_modio_package(2, "Delad", {"[S] Shared Pools": modinfo("shared-pools", "Shared Pools")})
        self.add_modio_package(3, "Valfri", {"[V] Valfri mod": modinfo("valfri", "Valfri mod")})
        self.add_modio_package(4, "Tung", {"[T] Tung mod": modinfo("tung", "Tung mod")})
        self.add_manual_mod("[Misc] No Snow and Rain", modinfo("ChristerHQ_NoSnowAndRain", "No Snow and Rain"))
        self.manual_key = "manual:[Misc] No Snow and Rain"

    def make_api(self, game_running: bool = False) -> Api:
        patcher = mock.patch("anno_mod_manager.api.is_game_running", return_value=game_running)
        patcher.start()
        self.addCleanup(patcher.stop)
        return Api(self.paths)

    def package(self, payload: dict, key: str) -> dict:
        return next(item for item in payload["packages"] if item["key"] == key)


class BootstrapTests(ApiTestCase):
    def test_bootstrap_lists_builtin_profiles_and_paths(self) -> None:
        api = self.make_api()
        data = api.bootstrap()
        self.assertTrue(data["ok"])
        slugs = {item["slug"] for item in data["profiles"]}
        self.assertEqual(slugs, {"core", "core-optional", "all", "vanilla"})
        self.assertEqual(data["activeProfile"], "all")
        self.assertIsNone(data["applied"])
        self.assertEqual(data["stats"]["packages"], 5)
        self.assertEqual(data["stats"]["mods"], 5)
        self.assertEqual(data["stats"]["stashed"], 0)
        self.assertIn("mods", data["paths"])

    def test_bootstrap_reports_game_running(self) -> None:
        self.assertTrue(self.make_api(game_running=True).bootstrap()["gameRunning"])


class PackagesTests(ApiTestCase):
    def test_packages_for_all_profile(self) -> None:
        api = self.make_api()
        data = api.packages("all")
        self.assertTrue(data["ok"])
        self.assertEqual(data["profile"]["slug"], "all")
        self.assertEqual(data["summary"]["modsOn"], 5)
        self.assertEqual(data["summary"]["modsOff"], 0)
        self.assertEqual(data["summary"]["packagesWantedOn"], 5)
        self.assertEqual(data["summary"]["problemErrors"], 0)
        self.assertTrue(all(item["wantedOn"] for item in data["packages"]))
        karn = self.package(data, "1")
        self.assertEqual(karn["title"], "Kärnmod")
        self.assertEqual([mod["id"] for mod in karn["mods"]], ["karn"])
        self.assertEqual(karn["mods"][0]["dependencies"], ["shared-pools"])
        self.assertFalse(karn["stashed"])

    def test_packages_for_vanilla_profile(self) -> None:
        api = self.make_api()
        data = api.packages("vanilla")
        self.assertEqual(data["summary"]["modsOn"], 0)
        self.assertEqual(data["summary"]["toPause"], 5)
        self.assertTrue(all(not item["wantedOn"] for item in data["packages"]))

    def test_set_package_base_none_adds_and_removes(self) -> None:
        api = self.make_api()
        data = api.set_package("vanilla", "1", True)
        self.assertIn("1", data["profile"]["packages"])
        self.assertTrue(self.package(data, "1")["wantedOn"])
        self.assertEqual(data["summary"]["modsOn"], 1)
        # karn kräver shared-pools -> fel tills paket 2 också är på
        self.assertEqual(data["summary"]["problemErrors"], 1)
        self.assertTrue(any("kräver" in problem["message"] for problem in self.package(data, "1")["problems"]))
        data = api.set_package("vanilla", "2", True)
        self.assertEqual(data["summary"]["problemErrors"], 0)
        data = api.set_package("vanilla", "1", False)
        self.assertNotIn("1", data["profile"]["packages"])
        stored = json.loads((self.data_dir / "profiles" / "vanilla.json").read_text(encoding="utf-8"))
        self.assertEqual(stored["packages"], ["2"])

    def test_set_package_base_all_excludes_and_restores(self) -> None:
        api = self.make_api()
        data = api.set_package("all", "4", False)
        self.assertEqual(data["profile"]["packages"], ["4"])
        self.assertFalse(self.package(data, "4")["wantedOn"])
        self.assertEqual(data["plan"]["pause"], ["4"])
        data = api.set_package("all", "4", True)
        self.assertEqual(data["profile"]["packages"], [])
        self.assertTrue(self.package(data, "4")["wantedOn"])

    def test_set_package_unknown_key(self) -> None:
        api = self.make_api()
        result = api.set_package("all", "999", True)
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], "unknown-package")

    def test_unknown_profile_gives_error_dict(self) -> None:
        api = self.make_api()
        result = api.packages("finns-inte")
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], "profile")

    def test_stashed_package_is_marked(self) -> None:
        api = self.make_api()
        api.apply_profile("vanilla")
        data = api.packages("all")
        self.assertTrue(self.package(data, "1")["stashed"])
        self.assertEqual(data["summary"]["packagesStashed"], 5)
        self.assertEqual(data["summary"]["toRestore"], 5)


class ProfileCrudTests(ApiTestCase):
    def test_create_empty_and_cloned_profile(self) -> None:
        api = self.make_api()
        created = api.create_profile("Min egen")
        self.assertTrue(created["ok"])
        slug = created["created"]
        self.assertIn(slug, {item["slug"] for item in created["profiles"]})
        api.set_package(slug, "3", True)

        cloned = api.create_profile("Min egen (kopia)", clone_from=slug)
        clone_slug = cloned["created"]
        self.assertNotEqual(clone_slug, slug)
        self.assertIn(clone_slug, {item["slug"] for item in cloned["profiles"]})
        data = api.packages(clone_slug)
        self.assertEqual(data["profile"]["packages"], ["3"])
        self.assertEqual(data["profile"]["title"], "Min egen (kopia)")

        again = api.create_profile("Tredje")
        self.assertNotIn(again["created"], {slug, clone_slug})

    def test_create_profile_requires_title(self) -> None:
        api = self.make_api()
        result = api.create_profile("   ")
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], "title")

    def test_delete_profile_and_delete_applied_profile(self) -> None:
        api = self.make_api()
        api.apply_profile("vanilla")
        self.assertEqual(api.bootstrap()["applied"]["profile"], "vanilla")
        result = api.delete_profile("vanilla")
        self.assertTrue(result["ok"])
        self.assertNotIn("vanilla", {item["slug"] for item in result["profiles"]})
        self.assertIsNone(result["applied"])
        missing = api.delete_profile("vanilla")
        self.assertFalse(missing["ok"])
        self.assertEqual(missing["error"], "not-found")


class ApplyTests(ApiTestCase):
    def test_apply_pauses_and_updates_applied(self) -> None:
        api = self.make_api()
        result = api.apply_profile("vanilla")
        self.assertTrue(result["ok"], result)
        self.assertEqual({item["key"] for item in result["appliedNow"]["paused"]}, {"1", "2", "3", "4", self.manual_key})
        self.assertEqual(result["appliedNow"]["restored"], [])
        self.assertTrue(self.package(result, "1")["stashed"])
        self.assertEqual(result["summary"]["packagesStashed"], 5)
        self.assertEqual(result["applied"]["profile"], "vanilla")
        self.assertEqual(len(result["applied"]["paused"]), 5)
        self.assertFalse((self.modio_mods / "1").exists())
        self.assertTrue((self.paths.modio_stash_dir / "1").is_dir())

    def test_apply_restores_again(self) -> None:
        api = self.make_api()
        api.apply_profile("vanilla")
        result = api.apply_profile("all")
        self.assertTrue(result["ok"], result)
        self.assertEqual(len(result["appliedNow"]["restored"]), 5)
        self.assertEqual(result["appliedNow"]["paused"], [])
        self.assertEqual(result["summary"]["packagesStashed"], 0)
        self.assertTrue((self.modio_mods / "1").is_dir())
        self.assertTrue((self.user_mods / "[Misc] No Snow and Rain").is_dir())

    def test_apply_with_errors_is_blocked_until_fix(self) -> None:
        api = self.make_api()
        api.set_package("vanilla", "1", True)  # karn saknar shared-pools
        blocked = api.apply_profile("vanilla")
        self.assertFalse(blocked["ok"])
        self.assertEqual(blocked["error"], "profile-errors")
        self.assertTrue(blocked["problems"])
        self.assertTrue((self.modio_mods / "1").is_dir())  # inget flyttat

        fixed = api.apply_profile("vanilla", fix=True)
        self.assertTrue(fixed["ok"], fixed)
        self.assertTrue(fixed["appliedNow"]["fixChanges"])
        self.assertIn("shared-pools", fixed["profile"]["extraMods"])
        # Både 1 och 2 är kvar (shared-pools finns i extraMods), 3, 4 och manual är pausade.
        self.assertTrue((self.modio_mods / "1").is_dir())
        self.assertTrue((self.modio_mods / "2").is_dir())
        self.assertTrue((self.paths.modio_stash_dir / "3").is_dir())

    def test_apply_refused_when_game_running(self) -> None:
        api = self.make_api(game_running=True)
        result = api.apply_profile("vanilla")
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], "game-running")
        self.assertTrue((self.modio_mods / "1").is_dir())
        # --force går ändå
        forced = api.apply_profile("vanilla", force=True)
        self.assertTrue(forced["ok"], forced)
        self.assertFalse((self.modio_mods / "1").exists())

    def test_apply_when_nothing_to_do(self) -> None:
        api = self.make_api()
        result = api.apply_profile("all")
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["appliedNow"]["paused"], [])
        self.assertEqual(result["appliedNow"]["restored"], [])
        self.assertEqual(result["applied"]["profile"], "all")


class ResetTests(ApiTestCase):
    def test_reset_restores_everything(self) -> None:
        api = self.make_api()
        api.apply_profile("vanilla")
        result = api.reset_all()
        self.assertTrue(result["ok"], result)
        self.assertEqual(len(result["resetNow"]["restored"]), 5)
        self.assertIsNone(result["applied"])
        self.assertEqual(result["stats"]["stashed"], 0)
        self.assertTrue((self.modio_mods / "1").is_dir())

    def test_reset_refused_when_game_running(self) -> None:
        api = self.make_api()
        api.apply_profile("vanilla")
        api2 = self.make_api(game_running=True)
        result = api2.reset_all()
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], "game-running")
        self.assertTrue((self.paths.modio_stash_dir / "1").is_dir())


class VerifyTests(ApiTestCase):
    LOG_TEXT = (
        "[2026-12-26 18:00:00.000] [info] Load mods\n"
        "[2026-12-26 18:00:01.000] [info] Load [A] Kärnmod (1.0, karn) from x\n"
        "[2026-12-26 18:00:01.100] [info] Load [S] Shared Pools (1.0, shared-pools) from x\n"
        "[2026-12-26 18:00:02.000] [info] Loading complete\n"
    )

    def test_verify_reports_lists(self) -> None:
        api = self.make_api()
        self.write_log(self.LOG_TEXT)
        result = api.verify_profile("vanilla")
        self.assertTrue(result["ok"])
        self.assertFalse(result["matches"])
        self.assertEqual(result["loadedCount"], 2)
        self.assertEqual({item["id"] for item in result["unexpected"]}, {"karn", "shared-pools"})
        self.assertEqual(result["missing"], [])
        self.assertTrue(result["complete"])

    def test_verify_without_log(self) -> None:
        api = self.make_api()
        result = api.verify_profile("all")
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], "no-log")


if __name__ == "__main__":
    unittest.main()
