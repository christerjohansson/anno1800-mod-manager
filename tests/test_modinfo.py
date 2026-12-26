"""Tester för den förlåtande läsningen av modinfo.json."""

from __future__ import annotations

import unittest
from pathlib import Path

from anno_mod_manager.modinfo import ModInfoError, load_json_lenient, localized, mod_from_modinfo


class LoadJsonLenientTests(unittest.TestCase):
    def test_utf8_with_bom(self) -> None:
        raw = '\ufeff{"ModID": "x"}'.encode("utf-8")
        self.assertEqual(load_json_lenient(raw)["ModID"], "x")

    def test_cp1252_byte(self) -> None:
        raw = '{"ModID": "x", "Note": "pris 5 £"}'.encode("cp1252")
        self.assertIn("£", load_json_lenient(raw)["Note"])

    def test_trailing_comma_is_tolerated(self) -> None:
        self.assertEqual(load_json_lenient(b'{"ModID": "x",}')["ModID"], "x")

    def test_broken_json_raises(self) -> None:
        with self.assertRaises(ModInfoError):
            load_json_lenient(b'{"ModID": }')

    def test_non_object_raises(self) -> None:
        with self.assertRaises(ModInfoError):
            load_json_lenient(b"[1, 2, 3]")

    def test_empty_raises(self) -> None:
        with self.assertRaises(ModInfoError):
            load_json_lenient(b"   ")


class LocalizedTests(unittest.TestCase):
    def test_prefers_english(self) -> None:
        self.assertEqual(localized({"German": "Hallo", "English": "Hello"}), "Hello")

    def test_falls_back_to_any_language(self) -> None:
        self.assertEqual(localized({"German": "Hallo"}), "Hallo")

    def test_plain_string(self) -> None:
        self.assertEqual(localized("  Text  "), "Text")

    def test_empty(self) -> None:
        self.assertEqual(localized(None), "")


class ModFromModinfoTests(unittest.TestCase):
    def build(self, data: dict, fallback_id: str = "folder", fallback_name: str = "Folder") -> object:
        return mod_from_modinfo(data, package_key="1", source="mod.io", path=Path("x"), fallback_id=fallback_id, fallback_name=fallback_name)

    def test_fields_are_read(self) -> None:
        mod = self.build(
            {
                "ModID": "jakob_diagonal_residences",
                "ModName": {"English": "Diagonal Residences (Jakob)", "German": "Diagonale Wohnhäuser"},
                "Version": "1.10.1",
                "Category": {"English": "Building"},
                "CreatorName": "Jakob",
                "ModDependencies": ["shared-pools-and-definitions", "shared-pools-and-definitions", ""],
                "LoadAfterIds": ["a", "b"],
                "IncompatibleIds": ["other-mod"],
                "DeprecateIds": ["old-id"],
            }
        )
        self.assertEqual(mod.mod_id, "jakob_diagonal_residences")
        self.assertEqual(mod.name, "Diagonal Residences (Jakob)")
        self.assertEqual(mod.version, "1.10.1")
        self.assertEqual(mod.category, "Building")
        self.assertEqual(mod.creator, "Jakob")
        self.assertEqual(mod.dependencies, ("shared-pools-and-definitions",))
        self.assertEqual(mod.load_after, ("a", "b"))
        self.assertEqual(mod.incompatible, ("other-mod",))

    def test_missing_id_uses_folder_name(self) -> None:
        mod = self.build({"ModName": {"English": "Namnlös"}}, fallback_id="Min mod")
        self.assertEqual(mod.mod_id, "Min mod")

    def test_missing_name_uses_folder_name(self) -> None:
        mod = self.build({"ModID": "abc"}, fallback_id="mapp", fallback_name="Min mod")
        self.assertEqual(mod.mod_id, "abc")
        self.assertEqual(mod.name, "Min mod")

    def test_missing_lists_become_empty(self) -> None:
        mod = self.build({"ModID": "abc", "ModDependencies": None})
        self.assertEqual(mod.dependencies, ())
        self.assertEqual(mod.incompatible, ())


if __name__ == "__main__":
    unittest.main()
