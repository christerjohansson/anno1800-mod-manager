"""Tester för processkontrollen (tasklist)."""

from __future__ import annotations

import unittest
from unittest import mock

from anno_mod_manager import process


class IsGameRunningTests(unittest.TestCase):
    """tasklist kan svara med bytes i konsolens teckenkodning – det ska inte krascha."""

    def _run(self, **kwargs: object) -> bool:
        with mock.patch.object(process.os, "name", "nt"):
            with mock.patch.object(process.subprocess, "run", **kwargs):
                return process.is_game_running()

    def test_ascii_process_name_is_found(self) -> None:
        fake = mock.Mock(stdout=b"Anno1800.exe                 16952 Console                    1    123 K\r\n")
        self.assertTrue(self._run(return_value=fake))

    def test_non_utf8_output_without_game(self) -> None:
        fake = mock.Mock(stdout=b"\xff\xfe Ingen process \xe4r ig\xe5ng\r\n")
        self.assertFalse(self._run(return_value=fake))

    def test_none_stdout(self) -> None:
        self.assertFalse(self._run(return_value=mock.Mock(stdout=None)))

    def test_tasklist_failure_counts_as_not_running(self) -> None:
        self.assertFalse(self._run(side_effect=OSError("tasklist saknas")))

    def test_timeout_counts_as_not_running(self) -> None:
        import subprocess

        self.assertFalse(self._run(side_effect=subprocess.TimeoutExpired("tasklist", 15)))


if __name__ == "__main__":
    unittest.main()
