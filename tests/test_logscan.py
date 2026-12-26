"""Tester för tolkningen av mod-loader.log."""

from __future__ import annotations

import unittest

from anno_mod_manager.logscan import parse_log_text, parse_load_message, verify_session
from anno_mod_manager.profiles import Resolution

LOG = """\
[2026-12-26 16:00:00.000] [info] Load mods
[2026-12-26 16:00:01.000] [info] Load [Gammal] Mod (1.0, gammal) from C:\\old\\mod
[2026-12-26 16:00:02.000] [info] Loading complete
[2026-12-26 17:06:44.017] [info] Load mods
[2026-12-26 17:06:45.400] [info] Load [AddOn] Green Energy (1.7, Green Energy) from C:\\mods\\3323474\\[AddOn] Green_Energy
[2026-12-26 17:06:46.000] [info] Load [Building] Diagonal Residences (Jakob) (1.10.1, jakob_diagonal_residences) from C:\\mods\\2816085\\[Building] Diagonal Residences (Jakob)
[2026-12-26 17:06:47.000] [info] Load [Namn med (parenteser)] Udda (2.0, udda_mod) from C:\\mods\\udda
[2026-12-26 17:07:10.222] [info] Load [Gameplay] Arctic Fishery (Kurila) (1.0.1, arctic_fishery_kurila) from C:\\mods\\4343892
[2026-12-26 17:20:28.327] [warning] [UI] Building size in title (User2808): No matching node
[2026-12-26 17:20:28.330] [error] [Building] X (xmod): missing a dependency
[2026-12-26 17:21:10.000] [info] Loading complete
"""


class ParseLoadMessageTests(unittest.TestCase):
    def test_name_with_parentheses(self) -> None:
        parsed = parse_load_message("Load [Building] Diagonal Residences (Jakob) (1.10.1, jakob_diagonal_residences) from C:\\m\\x")
        self.assertEqual(parsed, ("[Building] Diagonal Residences (Jakob)", "1.10.1", "jakob_diagonal_residences", "C:\\m\\x"))

    def test_mod_id_with_parentheses(self) -> None:
        parsed = parse_load_message(
            "Load [Gameplay] Warehouse Loading Ramps (x2) (1.0, Warehouse Loading Ramps (x2)) from C:\\mods\\3309812\\[Gameplay] Warehouse Loading Ramps (x2)"
        )
        self.assertEqual(
            parsed,
            (
                "[Gameplay] Warehouse Loading Ramps (x2)",
                "1.0",
                "Warehouse Loading Ramps (x2)",
                "C:\\mods\\3309812\\[Gameplay] Warehouse Loading Ramps (x2)",
            ),
        )

    def test_unversioned(self) -> None:
        parsed = parse_load_message("Load Min mod (unversioned, min_mod) from D:\\m")
        self.assertEqual(parsed, ("Min mod", "unversioned", "min_mod", "D:\\m"))

    def test_other_lines_are_ignored(self) -> None:
        self.assertIsNone(parse_load_message("Loading complete"))
        self.assertIsNone(parse_load_message("Load mods"))
        self.assertIsNone(parse_load_message("Load [X] trasig rad utan from"))


class ParseLogTests(unittest.TestCase):
    def test_last_session_wins(self) -> None:
        session = parse_log_text(LOG)
        self.assertIsNotNone(session)
        self.assertEqual(session.started, "2026-12-26 17:06:44.017")
        self.assertTrue(session.complete)
        self.assertEqual(
            set(session.loaded),
            {"Green Energy", "jakob_diagonal_residences", "udda_mod", "arctic_fishery_kurila"},
        )
        self.assertNotIn("gammal", session.loaded)
        self.assertEqual(session.loaded["udda_mod"].name, "[Namn med (parenteser)] Udda")
        self.assertEqual(session.loaded["udda_mod"].version, "2.0")
        self.assertEqual(len(session.warnings), 1)
        self.assertEqual(len(session.errors), 1)

    def test_no_marker_returns_none(self) -> None:
        self.assertIsNone(parse_log_text("[2026-12-26 17:00:00.000] [info] Något annat\n"))

    def test_empty_log(self) -> None:
        self.assertIsNone(parse_log_text(""))

    def test_incomplete_session(self) -> None:
        session = parse_log_text("[2026-12-26 17:00:00.000] [info] Load mods\n[2026-12-26 17:00:01.000] [info] Load A (1.0, a) from x\n")
        self.assertFalse(session.complete)
        self.assertEqual(set(session.loaded), {"a"})

    def test_no_active_mods(self) -> None:
        session = parse_log_text("[2026-12-26 17:00:00.000] [info] Load mods\n[2026-12-26 17:00:01.000] [info] No active mods available\n[2026-12-26 17:00:02.000] [info] Loading complete\n")
        self.assertTrue(session.no_active_mods)
        self.assertEqual(session.loaded, {})


class VerifyTests(unittest.TestCase):
    def test_ok_when_log_matches_profile(self) -> None:
        session = parse_log_text(LOG)
        resolution = Resolution(enabled={"Green Energy", "udda_mod"}, disabled={"jakob_diagonal_residences", "arctic_fishery_kurila"})
        result = verify_session(session, resolution)
        self.assertFalse(result.ok)  # två mods laddades trots att de är avstängda i profilen
        self.assertEqual(result.unexpected, ["arctic_fishery_kurila", "jakob_diagonal_residences"])
        self.assertEqual(result.missing, [])

    def test_matches(self) -> None:
        session = parse_log_text(LOG)
        enabled = {"Green Energy", "udda_mod", "jakob_diagonal_residences", "arctic_fishery_kurila"}
        resolution = Resolution(enabled=enabled, disabled={"annan_mod"})
        result = verify_session(session, resolution)
        self.assertTrue(result.ok)
        self.assertEqual(result.missing, [])
        self.assertEqual(result.unexpected, [])

    def test_missing_and_incomplete(self) -> None:
        session = parse_log_text("[2026-12-26 17:00:00.000] [info] Load mods\n[2026-12-26 17:00:01.000] [info] Load A (1.0, a) from x\n")
        resolution = Resolution(enabled={"a", "b"}, disabled=set())
        result = verify_session(session, resolution)
        self.assertFalse(result.ok)
        self.assertEqual(result.missing, ["b"])


if __name__ == "__main__":
    unittest.main()
