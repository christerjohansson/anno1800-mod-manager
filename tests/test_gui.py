"""Tester för skrivbordsappens hjälpfunktioner (utan att öppna något fönster)."""

from __future__ import annotations

import os
import unittest

from anno_mod_manager import gui


class IconPathTests(unittest.TestCase):
    def test_icon_file_exists_in_the_repository(self) -> None:
        path = gui.icon_path()
        self.assertIsNotNone(path)
        self.assertTrue(path.is_file())

    def test_windows_uses_ico(self) -> None:
        # pywebview/WinForms (System.Drawing.Icon) klarar bara .ico – en .png kraschade
        # fönsterskapandet i 1.0.0 så att appen avslutades utan att visa något fönster.
        path = gui.icon_path()
        if os.name == "nt":
            self.assertEqual(path.suffix.lower(), ".ico")
        else:
            self.assertEqual(path.suffix.lower(), ".png")


if __name__ == "__main__":
    unittest.main()
