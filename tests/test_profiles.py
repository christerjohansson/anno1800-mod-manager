"""Tester för profiler, upplösning och beroendekontroll."""

from __future__ import annotations

import json
import unittest

from support import FakeAnnoTestCase, modinfo

from anno_mod_manager.catalog import scan
from anno_mod_manager.profiles import (
    Profile,
    ProfileError,
    ProfileStore,
    add_missing_dependencies,
    resolve,
)


class ProfileValidationTests(unittest.TestCase):
    def test_valid_roundtrip(self) -> None:
        profile = Profile(slug="min-profil_1", title="Min", base="none", packages=["1", "1", " "], extra_mods=["a"], disabled_mods=["b"])
        profile.validate()
        self.assertEqual(profile.packages, ["1"])
        self.assertEqual(Profile.from_dict(profile.to_dict()).to_dict(), profile.to_dict())

    def test_bad_slug(self) -> None:
        with self.assertRaises(ProfileError):
            Profile(slug="Min Profil!", title="x").validate()

    def test_bad_base(self) -> None:
        with self.assertRaises(ProfileError):
            Profile(slug="ok", title="x", base="some").validate()

    def test_missing_title(self) -> None:
        with self.assertRaises(ProfileError):
            Profile(slug="ok", title="  ").validate()

    def test_wrong_format(self) -> None:
        with self.assertRaises(ProfileError):
            Profile.from_dict({"format": 99, "slug": "ok", "title": "x"})

    def test_list_fields_must_be_strings(self) -> None:
        with self.assertRaises(ProfileError):
            Profile.from_dict({"slug": "ok", "title": "x", "packages": [1, 2]})


class StoreTests(FakeAnnoTestCase):
    def test_save_load_list_delete(self) -> None:
        store = ProfileStore(self.data_dir / "profiles")
        self.assertEqual(store.list(), [])
        store.save(Profile(slug="b", title="Beta"))
        store.save(Profile(slug="a", title="Alfa"))
        self.assertEqual([p.slug for p in store.list()], ["a", "b"])
        self.assertEqual(store.load("a").title, "Alfa")
        self.assertTrue(store.delete("a"))
        self.assertFalse(store.delete("a"))
        with self.assertRaises(ProfileError):
            store.load("a")

    def test_broken_profile_is_listed_as_error(self) -> None:
        store = ProfileStore(self.data_dir / "profiles")
        store.dir.mkdir(parents=True)
        (store.dir / "trasig.json").write_text("{inte json", encoding="utf-8")
        self.assertEqual(store.list(), [])
        self.assertEqual(len(store.errors), 1)

    def test_slug_traversal_is_rejected(self) -> None:
        store = ProfileStore(self.data_dir / "profiles")
        with self.assertRaises(ProfileError):
            store.load("../state")


class ResolveTests(FakeAnnoTestCase):
    def setUp(self) -> None:
        super().setUp()
        # Paket 1: a (kräver shared) + b. Paket 2: shared. Paket 3: c (kräver b, inkompatibel med a).
        # Manuell: own.
        self.add_modio_package(1, "Ett", {"[A] A": modinfo("a", "A", ModDependencies=["shared"]), "[B] B": modinfo("b", "B")})
        self.add_modio_package(2, "Två", {"[S] Shared": modinfo("shared", "Shared")})
        self.add_modio_package(3, "Tre", {"[C] C": modinfo("c", "C", ModDependencies=["b"], IncompatibleIds=["a"])})
        # Paket 5 buntar också in "shared" (som mod.io-paket gör med delade bibliotek) + en egen mod x.
        self.add_modio_package(5, "Fem", {"[S] Shared igen": modinfo("shared", "Shared"), "[X] X": modinfo("x", "X")})
        self.add_manual_mod("[Misc] Egen", modinfo("own", "Egen"))
        self.catalog = scan(self.paths)

    def test_base_none_enables_only_listed_packages(self) -> None:
        resolution = resolve(Profile(slug="p", title="P", base="none", packages=["1"]), self.catalog)
        self.assertEqual(resolution.enabled, {"a", "b"})
        self.assertEqual(resolution.disabled, {"shared", "c", "x", "own"})
        self.assertEqual([p.kind for p in resolution.errors], ["dependency-disabled"])

    def test_base_none_with_manual_package(self) -> None:
        resolution = resolve(Profile(slug="p", title="P", base="none", packages=["manual:[Misc] Egen"]), self.catalog)
        self.assertEqual(resolution.enabled, {"own"})

    def test_base_all_disables_listed_packages(self) -> None:
        resolution = resolve(Profile(slug="p", title="P", base="all", packages=["3"]), self.catalog)
        self.assertEqual(resolution.disabled, {"c"})
        self.assertEqual(resolution.errors, [])
        self.assertIn("a", resolution.enabled)

    def test_shared_mod_stays_on_when_another_package_provides_it(self) -> None:
        # Paket 2 och 5 innehåller båda "shared". Stängs bara 2 av är shared fortfarande på.
        resolution = resolve(Profile(slug="p", title="P", base="all", packages=["2"]), self.catalog)
        self.assertIn("shared", resolution.enabled)
        # Stängs båda av blir shared av, och då saknar a sitt beroende.
        resolution = resolve(Profile(slug="p", title="P", base="all", packages=["2", "5"]), self.catalog)
        self.assertIn("shared", resolution.disabled)
        self.assertEqual([p.kind for p in resolution.errors if p.mod_id == "a"], ["dependency-disabled"])

    def test_package_selection_brings_its_own_mods_even_if_shared(self) -> None:
        resolution = resolve(Profile(slug="p", title="P", base="none", packages=["5"]), self.catalog)
        self.assertEqual(resolution.enabled, {"shared", "x"})

    def test_extra_and_disabled_mods(self) -> None:
        profile = Profile(slug="p", title="P", base="none", packages=["1"], extra_mods=["shared", "c"], disabled_mods=["b"])
        resolution = resolve(profile, self.catalog)
        self.assertEqual(resolution.enabled, {"a", "shared", "c"})
        self.assertIn("b", resolution.disabled)
        # c kräver b (som är avstängd) och är dessutom inkompatibel med a.
        kinds = {p.kind for p in resolution.errors}
        self.assertEqual(kinds, {"dependency-disabled", "incompatible"})

    def test_disabled_dependency_message_mentions_package(self) -> None:
        resolution = resolve(Profile(slug="p", title="P", base="none", packages=["1"]), self.catalog)
        problem = resolution.errors[0]
        self.assertEqual(problem.mod_id, "a")
        self.assertEqual(problem.other, "shared")
        self.assertIn("Två", problem.message)

    def test_incompatible_pair_reported_once(self) -> None:
        resolution = resolve(Profile(slug="p", title="P", base="all"), self.catalog)
        incompatible = [p for p in resolution.errors if p.kind == "incompatible"]
        # c är inkompatibel med a, men bara c deklarerar det -> exakt ett problem.
        self.assertEqual(len(incompatible), 1)
        self.assertEqual({incompatible[0].mod_id, incompatible[0].other}, {"a", "c"})

    def test_unknown_package_and_mods_are_warnings(self) -> None:
        profile = Profile(slug="p", title="P", base="none", packages=["999"], extra_mods=["nope"], disabled_mods=["nix"])
        resolution = resolve(profile, self.catalog)
        self.assertEqual(len(resolution.warnings), 3)
        self.assertEqual(resolution.errors, [])

    def test_add_missing_dependencies(self) -> None:
        profile = Profile(slug="p", title="P", base="none", packages=["1"])
        changes = add_missing_dependencies(profile, self.catalog)
        self.assertEqual(len(changes), 1)
        self.assertIn("shared", profile.extra_mods)
        self.assertEqual(resolve(profile, self.catalog).errors, [])

    def test_add_missing_dependencies_unblocks_disabled_mod(self) -> None:
        profile = Profile(slug="p", title="P", base="none", packages=["1"], disabled_mods=["shared"])
        changes = add_missing_dependencies(profile, self.catalog)
        # Först tas shared bort ur disabledMods, sedan läggs det till i extraMods eftersom paket 2 inte är på.
        self.assertEqual(len(changes), 2)
        self.assertNotIn("shared", profile.disabled_mods)
        self.assertIn("shared", profile.extra_mods)
        self.assertEqual(resolve(profile, self.catalog).errors, [])

    def test_missing_dependency_that_is_not_installed_is_a_warning(self) -> None:
        self.add_modio_package(4, "Fyra", {"[D] D": modinfo("d", "D", ModDependencies=["ghost"])})
        catalog = scan(self.paths)
        profile = Profile(slug="p", title="P", base="none", packages=["4"])
        self.assertEqual(add_missing_dependencies(profile, catalog), [])
        resolution = resolve(profile, catalog)
        self.assertEqual(resolution.errors, [])
        self.assertEqual([(w.kind, w.other) for w in resolution.warnings], [("missing-dependency", "ghost")])
        self.assertIn("Laddaren hoppar över", resolution.warnings[0].message)


if __name__ == "__main__":
    unittest.main()
